# -*- coding: utf-8 -*-
"""Setup tests for this package."""
from imio.esign import PLONE_VERSION
from imio.esign.audit import LOG_ID
from imio.esign.testing import IMIO_ESIGN_INTEGRATION_TESTING
from plone import api
from plone.app.testing import setRoles
from plone.app.testing import TEST_USER_ID

import unittest


if PLONE_VERSION >= 5:
    from Products.CMFPlone.utils import get_installer


class TestSetup(unittest.TestCase):
    """Test that imio.esign is properly installed."""

    layer = IMIO_ESIGN_INTEGRATION_TESTING

    def setUp(self):
        self.portal = self.layer["portal"]
        if PLONE_VERSION < 5:
            self.installer = api.portal.get_tool("portal_quickinstaller")
        else:
            self.installer = get_installer(self.portal, self.layer["request"])

    def test_product_installed(self):
        """Product is installed and IImioEsignLayer browser layer is registered."""
        # --- install state ---
        if PLONE_VERSION < 5:
            self.assertTrue(self.installer.isProductInstalled("imio.esign"))
        else:
            self.assertTrue(self.installer.is_product_installed("imio.esign"))

        # --- browser layer ---
        from imio.esign.interfaces import IImioEsignLayer
        from plone.browserlayer import utils

        self.assertIn(IImioEsignLayer, utils.registered_layers())

        # --- esign audit log entry ---
        log_ids = [e["log_id"] for e in api.portal.get_registry_record("imio.fpaudit.settings.log_entries")]
        self.assertIn(LOG_ID, log_ids)

        # --- icons: images on Plone 4, @@iconresolver names on Plone 6 (plone6 profile) ---
        action = self.portal.portal_actions.object_buttons.add_to_esign_session
        configlet = self.portal.portal_controlpanel.getActionObject("Products/imio_esign_settings")
        if PLONE_VERSION < 6:
            self.assertEqual(action.icon_expr, "string:$portal_url/++resource++imio.esign/add_to_esign_session.png")
            self.assertEqual(configlet.getIconExpression(),
                             "string:${portal_url}/++resource++imio.esign/parapheo.svg")
            self.assertIsNone(api.portal.get_registry_record("plone.icon.imio.esign-parapheo", default=None))
        else:
            self.assertEqual(action.icon_expr, "string:imio.esign-add_to_esign_session")
            self.assertEqual(configlet.getIconExpression(), "string:imio.esign-parapheo")
            self.assertEqual(configlet.getPermissions(), ("Plone Site Setup: Site", ))
            icons = self.portal.restrictedTraverse("@@iconresolver")
            self.assertTrue(icons.tag("imio.esign-parapheo").startswith("<svg"))
            self.assertIn("++plone++imio.esign/add_to_esign_session.png",
                          icons.tag("imio.esign-add_to_esign_session"))


class TestUninstall(unittest.TestCase):
    """Test that imio.esign uninstalls cleanly."""

    layer = IMIO_ESIGN_INTEGRATION_TESTING

    def setUp(self):
        self.portal = self.layer["portal"]
        roles_before = api.user.get_roles(TEST_USER_ID)
        setRoles(self.portal, TEST_USER_ID, ["Manager"])
        if PLONE_VERSION < 5:
            self.installer = api.portal.get_tool("portal_quickinstaller")
            self.installer.uninstallProducts(["imio.esign"])
        else:
            self.installer = get_installer(self.portal, self.layer["request"])
            self.installer.uninstall_product("imio.esign")
        setRoles(self.portal, TEST_USER_ID, roles_before)

    def test_product_uninstalled(self):
        """Product is uninstalled and what its profiles added is removed."""
        # --- uninstall state ---
        if PLONE_VERSION < 5:
            self.assertFalse(self.installer.isProductInstalled("imio.esign"))
        else:
            self.assertFalse(self.installer.is_product_installed("imio.esign"))

        # --- browser layer removed ---
        from imio.esign.interfaces import IImioEsignLayer
        from plone.browserlayer import utils

        self.assertNotIn(IImioEsignLayer, utils.registered_layers())

        # --- actions, configlet, registry records and audit log entry removed ---
        actions = self.portal.portal_actions
        for action_id in ("add_to_esign_session", "remove_from_esign_session", "remove_item_from_esign_session"):
            self.assertNotIn(action_id, actions.object_buttons.objectIds())
        self.assertNotIn("parapheo", actions.portal_tabs.objectIds())
        self.assertIsNone(self.portal.portal_controlpanel.getActionObject("Products/imio_esign_settings"))
        for name in ("imio.esign.enabled", "imio.esign.parapheo_url", "plone.icon.imio.esign-parapheo"):
            self.assertIsNone(api.portal.get_registry_record(name, default=None))
        log_ids = [e["log_id"] for e in api.portal.get_registry_record("imio.fpaudit.settings.log_entries")]
        self.assertNotIn(LOG_ID, log_ids)
