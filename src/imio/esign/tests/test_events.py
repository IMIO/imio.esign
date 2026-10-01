# -*- coding: utf-8 -*-
"""events tests for this package."""
from collective.iconifiedcategory.utils import calculate_category_id
from imio.esign.events import on_annex_added
from imio.esign.tests.base import BaseEsignTest
from imio.esign.tests.base import pdf_file
from imio.esign.tests.base import seal_tag
from imio.esign.tests.base import tag
from imio.esign.utils import add_files_to_session
from plone import api
from plone.namedfile.file import NamedBlobFile
from Products.statusmessages.interfaces import IStatusMessage
from zope.annotation.interfaces import IAnnotations
from zope.event import notify
from zope.lifecycleevent import ObjectModifiedEvent


class TestEvents(BaseEsignTest):
    """Tests for the events module."""

    def _add_annex(self, annex_id, file_object):
        """Create an annex holding the given file in folder0."""
        return api.content.create(
            container=self.portal["folder0"],
            type="annex",
            id=annex_id,
            title=u"Tagged annex",
            content_category=calculate_category_id(self.portal["annexes_types"]["annexes"]["to_sign"]),
            scan_id="0123456000009{}".format(len(self.portal["folder0"])),
            file=file_object,
        )

    def test_on_annex_added(self):
        """The acroform tags of a new annex are listed, the malformed ones apart, nothing without a tag."""
        # --- a file holding no tag says nothing ---
        self._add_annex("annex-no-tag", pdf_file(u"no tag here"))
        self.assertEqual(IStatusMessage(self.request).show(), [])

        # --- signature and seal tags, in document order, duplicates listed every time ---
        self._add_annex("annex-tags", pdf_file(tag(2), tag(1), seal_tag(), seal_tag()))
        messages = IStatusMessage(self.request).show()
        self.assertEqual(len(messages), 1)
        self.assertEqual(messages[0].type, "info")
        self.assertIn(u"Tagged annex", messages[0].message)
        self.assertIn(u"Signer2, Signer1, SCEAU, SCEAU", messages[0].message)

        # --- a malformed tag is warned about apart: Signer0 cannot be filled by any signer ---
        self._add_annex("annex-signer0-and-1", pdf_file(tag(0), tag(1)))
        messages = IStatusMessage(self.request).show()
        self.assertEqual([message.type for message in messages], ["info", "warning"])
        self.assertNotIn(u"Signer0", messages[0].message)
        self.assertIn(u"Signer1", messages[0].message)
        self.assertIn(tag(0), messages[1].message)

    def test_on_annex_added_generated_file(self):
        """A file produced from a template says nothing: its tags come from the template."""
        # --- while the generation view is publishing, before it writes its annotation ---
        class _FakeView(object):
            __name__ = "persistent-document-generation"

        self.request["PUBLISHED"] = _FakeView()
        self._add_annex("annex-generated", pdf_file(tag(1), seal_tag()))
        self.assertEqual(IStatusMessage(self.request).show(), [])
        del self.request.other["PUBLISHED"]

        # --- later, on a file that already carries the generation annotation ---
        annex = self._add_annex("annex-annotated", pdf_file(tag(1)))
        IStatusMessage(self.request).show()  # consume the message of the creation above
        IAnnotations(annex)["documentgenerator"] = {"template_uid": "some-uid"}
        on_annex_added(annex, None)
        self.assertEqual(IStatusMessage(self.request).show(), [])

    def test_on_categorized_annex_updated(self):
        """Renaming an annex keeps its session filename unique, without conflicting with itself."""
        signers = [("user1", "user1@sign.com", "User 1", "Position 1")]
        annex0 = self.portal["folder0"]["annex0"]
        annex2 = self.portal["folder0"]["annex2"]
        sid, session = add_files_to_session(signers, (annex0.UID(), annex2.UID()))[-1]
        self.assertEqual([f["filename"] for f in session["files"]], [u"annex0.pdf", u"annex2.pdf"])
        # renamed to a name already used in the session: deduplicated
        annex2.file.filename = u"annex0.pdf"
        notify(ObjectModifiedEvent(annex2))
        self.assertEqual([f["filename"] for f in session["files"]], [u"annex0.pdf", u"annex0-1.pdf"])
        # updated again: the generated name is the one it already has, it must not drift to annex0-2.pdf
        annex2.setTitle("New Annex 2")
        notify(ObjectModifiedEvent(annex2))
        self.assertEqual([f["filename"] for f in session["files"]], [u"annex0.pdf", u"annex0-1.pdf"])
        self.assertEqual(session["files"][1]["title"], "New Annex 2")

    def test_on_categorized_annex_updated_size(self):
        """When the file size of an annex changed, only the size of the session holding it is updated,
        not the size of the other sessions of the same container."""
        annex0 = self.portal["folder0"]["annex0"]
        annex2 = self.portal["folder0"]["annex2"]
        # different signers: 2 sessions for the same container
        sid0, session0 = add_files_to_session(
            [("user1", "user1@sign.com", "User 1", "Position 1")], (annex0.UID(),))[-1]
        sid2, session2 = add_files_to_session(
            [("user2", "user2@sign.com", "User 2", "Position 2")], (annex2.UID(),))[-1]
        self.assertNotEqual(sid0, sid2)
        size0, size2 = session0["size"], session2["size"]
        old_filesize = annex0.file.size
        annex0.file = NamedBlobFile(data=b"x" * (old_filesize + 100), filename=annex0.file.filename)
        notify(ObjectModifiedEvent(annex0))
        self.assertEqual(session0["size"], size0 + 100)
        self.assertEqual(session2["size"], size2)
