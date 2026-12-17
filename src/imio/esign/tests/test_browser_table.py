# -*- coding: utf-8 -*-

from imio.esign import PLONE_VERSION
from imio.esign.browser.table import icon
from imio.esign.browser.table import icon_src
from imio.esign.browser.table import SignersColumn
from imio.esign.config import set_esign_registry_enforce_signers_order
from imio.esign.tests.base import BaseEsignTest


class TestSignersColumn(BaseEsignTest):

    def test_header(self):
        """When the signers order is enforced, the header specifies the signing order
        and a help icon explains it may differ from the order on the document."""
        column = SignersColumn(self.portal, self.request, None)
        self.assertEqual(column.header, u"Signers")
        self.assertEqual(column.renderHeadCell(), u"Signers")
        set_esign_registry_enforce_signers_order(True)
        self.assertEqual(column.header, u"Signers (signing order)")
        head = column.renderHeadCell()
        self.assertTrue(head.startswith(u"Signers (signing order) <span "))
        self.assertIn(
            u"title='Signers are listed in the enforced signing order, "
            u"it may be different from the order of the signers on the document.'", head)
        self.assertIn(u"fa-question-circle" if PLONE_VERSION < 6 else u"<svg", head)

    def test_icon(self):
        """Font Awesome on Plone 4, an inline svg of @@iconresolver on Plone 6."""
        res = icon("fa fa-info-circle", "info-circle", u"Info <b>", "help")
        self.assertIn(u"title='Info &lt;b&gt;'", res)
        if PLONE_VERSION < 6:
            self.assertEqual(res, u"<span class='fa fa-info-circle help' title='Info &lt;b&gt;'></span>")
        else:
            self.assertTrue(res.startswith(u"<span class='help' title='Info &lt;b&gt;'><svg"))
        self.assertNotIn(u"title=", icon("far fa-question-circle", "question-circle").split(u">")[0])

    def test_icon_src(self):
        """The image on Plone 4, the @@iconresolver icon URL on Plone 6."""
        seal = icon_src("++resource++imio.esign/seal.png", "patch-check")
        parapheo = icon_src("/++resource++imio.esign/parapheo.svg", "imio.esign-parapheo")
        if PLONE_VERSION < 6:
            self.assertEqual(seal, "++resource++imio.esign/seal.png")
            self.assertEqual(parapheo, "/++resource++imio.esign/parapheo.svg")
        else:
            portal_url = self.portal.absolute_url()
            self.assertEqual(seal, portal_url + "/++plone++bootstrap-icons/patch-check.svg")
            # registered by the plone6 profile
            self.assertEqual(parapheo, portal_url + "/++plone++imio.esign/parapheo.svg")
