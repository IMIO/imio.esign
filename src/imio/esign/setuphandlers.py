# -*- coding: utf-8 -*-
from imio.esign import PLONE_VERSION
from imio.esign.audit import LOG_ID
from imio.esign.config import get_esign_registry_parapheo_url
from imio.esign.config import get_esign_registry_signing_users_email_content
from imio.esign.config import set_esign_registry_parapheo_url
from imio.esign.config import set_esign_registry_signing_users_email_content
from imio.esign.config import SIGNERS_EMAIL_CONTENT
from imio.helpers.path import is_test_url
from plone.registry.interfaces import IRegistry
from Products.CMFPlone.interfaces import INonInstallable
from zope.component import getUtility
from zope.interface import implementer


@implementer(INonInstallable)
class HiddenProfiles(object):
    def getNonInstallableProfiles(self):
        """Hide the plone6 and uninstall profiles from site-creation and quickinstaller."""
        return [
            "imio.esign:plone6",
            "imio.esign:uninstall",
        ]

    def getNonInstallableProducts(self):
        """Hide the upgrades package from site-creation and quickinstaller."""
        return ["imio.esign.upgrades"]


def post_install(context):
    """Post install script"""
    if not get_esign_registry_parapheo_url():
        if is_test_url():
            set_esign_registry_parapheo_url(u"https://simplycosi-1-test.trustsigneurope.com/login?tenantName=IMIO")
        else:
            set_esign_registry_parapheo_url(u"https://simplycosi-1.trustsigneurope.com/login?tenantName=IMIO")
    if not get_esign_registry_signing_users_email_content():
        set_esign_registry_signing_users_email_content(SIGNERS_EMAIL_CONTENT)
    configure_fpaudit()
    if PLONE_VERSION >= 6:
        context.runAllImportStepsFromProfile("profile-imio.esign:plone6")


def configure_fpaudit():
    """Add esign audit log entry to imio.fpaudit registry if not already present."""
    registry = getUtility(IRegistry)
    entries = list(registry.get("imio.fpaudit.settings.log_entries") or [])
    if not any(e.get("log_id") == LOG_ID for e in entries):
        entries.append({u"log_id": LOG_ID, u"audit_log": u"esign.log",
                        u"log_format": u"%(asctime)s - %(message)s"})
        registry["imio.fpaudit.settings.log_entries"] = entries


def uninstall(context):
    """Remove the esign audit log entry of imio.fpaudit."""
    # the "plone.restapi: Use REST API" roles of rolemap.xml are kept:
    # restoring the plone.restapi default would give the REST API back to Anonymous
    registry = getUtility(IRegistry)
    entries = registry.get("imio.fpaudit.settings.log_entries")
    if entries:
        registry["imio.fpaudit.settings.log_entries"] = [e for e in entries if e.get("log_id") != LOG_ID]
