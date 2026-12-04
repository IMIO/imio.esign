# -*- coding: utf-8 -*-

from copy import copy
from imio.esign import _
from imio.helpers.emailer import validate_email_addresses
from plone.app.registry.browser.controlpanel import ControlPanelFormWrapper
from plone.app.registry.browser.controlpanel import RegistryEditForm
from plone.app.z3cform.wysiwyg import WysiwygFieldWidget
from plone.autoform.directives import widget
from plone.z3cform import layout
from z3c.form.browser.orderedselect import OrderedSelectFieldWidget
from zope import schema
from zope.interface import implementer
from zope.interface import Interface
from zope.interface import Invalid
from zope.schema.interfaces import IVocabularyFactory
from zope.schema.vocabulary import SimpleVocabulary


def validate_vat_number(va_nb):
    """Validate the VAT number format. It should start with BE followed by 10 digits,
    with the last 2 digits being a control checksum of the first 8 digits."""
    if not va_nb:
        return True

    # Check format: BE followed by 10 digits
    if not va_nb.startswith('BE'):
        raise Invalid(_("VAT number must start with 'BE'"))

    if len(va_nb) != 12:
        raise Invalid(_("VAT number must be 12 characters (BE + 10 digits)"))

    digits = va_nb[2:]
    if not digits.isdigit():
        raise Invalid(_("VAT number must contain 10 digits after 'BE'"))

    # Validate checksum: last 2 digits should be 97 - (first 8 digits modulo 97)
    first_eight = int(digits[:8])
    control = int(digits[8:10])
    expected_control = 97 - (first_eight % 97)

    if control != expected_control:
        raise Invalid(_("Invalid VAT number: checksum verification failed"))

    return True


class IImioEsignSettings(Interface):

    enabled = schema.Bool(
        title=_("Enabled?"),
        description=_("Is the eSign service enabled?"),
        default=True,
    )

    vat_number = schema.TextLine(
        title=_("VAT number"),
        description=_("VAT number used for esign billing (BE0123456789)."),
        constraint=validate_vat_number,
        required=True,
    )

    file_url = schema.URI(
        title=_("File URL download domain"),
        description=_("URL domain where the file can be downloaded."),
        required=False,
        default="https://documents.imio-egov.be/esign",
    )

    seal_code = schema.TextLine(
        title=_("Seal code"),
        description=_("Seal code given by eidas provider."),
        required=False,
    )

    seal_email = schema.TextLine(
        title=_("Seal email"),
        description=_("Email of the eidas provider account containing the seal image."),
        required=False,
    )

    sign_code = schema.TextLine(
        title=_("Sign code"),
        description=_("Sign code used to specify sign method. Keep empty to use default method."),
        required=False,
    )

    parapheo_url = schema.TextLine(
        title=_("Parapheo url"),
        description=_("Used in signers email template."),
        required=False,
    )

    widget("signing_users_email_content", WysiwygFieldWidget)
    signing_users_email_content = schema.Text(
        title=_("Email content model for signing users"),
        description=_(
            "Email content sent to users when inviting them to Parapheo. "
            "TAL compliant with variables: view, context, user_data, parapheo_url, request and modules."
        ),
        required=False,
    )

    max_session_size = schema.Int(
        title=_("Max session size (MB)"),
        description=_("Maximum size of the session in megabytes. If the total size of files to be signed exceeds this "
                      "limit, a new session will be created."),
        default=100,
        min=1,
        required=True,
    )

    max_session_files = schema.Int(
        title=_("Max session files"),
        description=_("Maximum number of files per session. If the number of files to be signed exceeds this "
                      "limit, a new session will be created."),
        default=25,
        min=1,
        required=True,
    )

    external_watchers = schema.TextLine(
        title=_("External watchers emails"),
        description=_("Multiple values must be separated by a comma."),
        constraint=validate_email_addresses,
        required=False,
    )

    enforce_signers_order = schema.Bool(
        title=_("Enforce signers order?"),
        description=_("If checked, signers must sign one after the other, following the signers order."),
        default=False,
        required=False,
    )

    widget("signers_order", OrderedSelectFieldWidget, size=10)
    signers_order = schema.List(
        title=_("Signers order"),
        description=_("Order in which signers sign, the first one first. Unlisted signers sign last."),
        # not a Choice: a registry import would reset the whole record when a stored id left the vocabulary
        value_type=schema.ASCIILine(),
        default=[],
        required=False,
    )

    check_annexes_tags_outside_session = schema.Bool(
        title=_("Check the signature and seal tags of annexes to sign that are not in a session yet?"),
        description=_(
            "If checked, when an annex to sign that is not in a session yet is added, set to sign or modified, "
            "its file is read and the signature and seal tags found are displayed. "
            "Reading the files may slow down adding a lot of annexes to sign at once, uncheck it in this case. "
            "This does not disable the checks of the annexes that are in a session: their wrong tags are still "
            "displayed on the annex and on its container and a session with wrong tags can not be sent."
        ),
        default=True,
        required=False,
    )

    check_generated_annexes_tags = schema.Bool(
        title=_("Check the signature and seal tags of annexes generated from a template?"),
        description=_(
            "If unchecked, the signature and seal tags of an annex generated from a template, or converted "
            "from another file, are not displayed when it is added, set to sign or modified: "
            "its tags come from the template."
        ),
        default=False,
        required=False,
    )


@implementer(IVocabularyFactory)
class SignersVocabulary(object):
    """Signers to order, as held position UID terms. Empty by default: the application overrides it."""

    def __call__(self, context):
        return SimpleVocabulary([])


class ImioEsignSettings(RegistryEditForm):
    schema = IImioEsignSettings
    schema_prefix = "imio.esign"
    label = _("Imio Esign Settings")

    def updateFields(self):
        """Choose the signers order among the imio.esign.signers vocabulary."""
        super(ImioEsignSettings, self).updateFields()
        field = copy(self.fields["signers_order"].field)
        field.value_type = schema.Choice(vocabulary="imio.esign.signers")
        self.fields["signers_order"].field = field


ImioEsignSettingsView = layout.wrap_form(
    ImioEsignSettings, ControlPanelFormWrapper
)
