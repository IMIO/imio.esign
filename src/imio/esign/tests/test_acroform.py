# -*- coding: utf-8 -*-
"""acroform tests for this package."""
from collections import OrderedDict
from imio.esign.acroform import check_file
from imio.esign.acroform import check_tags
from imio.esign.acroform import extract_text
from imio.esign.acroform import format_errors
from imio.esign.acroform import get_file_acroform_tags
from imio.esign.acroform import get_session_acroform_errors
from imio.esign.acroform import get_tag_ids
from imio.esign.acroform import join_errors
from imio.esign.acroform import validate_seal_count
from imio.esign.acroform import validate_signer_numbers
from imio.esign.tests.base import BaseEsignTest
from imio.esign.tests.base import ODT_CONTENT_TYPE
from imio.esign.tests.base import odt_file
from imio.esign.tests.base import pdf_file
from imio.esign.tests.base import seal_tag
from imio.esign.tests.base import tag
from imio.esign.tests.base import TESTS_DIR
from imio.esign.utils import add_files_to_session
from imio.helpers.utils import get_nbf_md5
from io import BytesIO
from mock import patch
from Products.statusmessages.interfaces import IStatusMessage
from plone.namedfile.file import NamedBlobFile
from zope.annotation.interfaces import IAnnotations

import os
import subprocess
import zipfile


class TestAcroform(BaseEsignTest):
    """Tests for the acroform module."""

    def setUp(self):
        super(TestAcroform, self).setUp()
        self.folder = self.portal["folder0"]
        self.annex = self.folder["annex0"]
        self.signers = [
            ("user1", "user1@sign.com", "User 1", "Position 1"),
            ("user2", "user2@sign.com", "User 2", "Position 2"),
        ]

    def test_extract_text(self):
        """pdf, odt and docx are read with their line breaks, unreadable files give u""."""
        # --- pdf ---
        self.assertIn(u"hello world\n", extract_text(pdf_file(u"hello world")))
        # pdftotext may add blank lines and a form feed
        lines = [line for line in extract_text(pdf_file(tag(1), u"text")).splitlines() if line.strip()]
        self.assertEqual(lines, [tag(1), u"text"])

        # --- odt: a paragraph is a line, the spans are dropped ---
        self.assertEqual(extract_text(odt_file(u"hello world")), u"hello world\n")
        self.assertEqual(extract_text(odt_file(tag(2), u'te<text:span text:style-name="T1">xt</text:span>')),
                         tag(2) + u"\ntext\n")
        # an empty-element line break may have a space before its slash
        self.assertEqual(extract_text(odt_file(u"a<text:line-break/>b<text:line-break />c")), u"a\nb\nc\n")

        # --- docx: a paragraph is a line, the runs are dropped ---
        buf = BytesIO()
        zip_file = zipfile.ZipFile(buf, "w")
        zip_file.writestr("word/document.xml", "<w:body><w:p><w:r><w:t>hello</w:t></w:r><w:r><w:t> world</w:t></w:r>"
                                               "<w:r><w:br/><w:t>text</w:t><w:cr /><w:t>end</w:t></w:r></w:p></w:body>")
        zip_file.close()
        docx = NamedBlobFile(data=buf.getvalue(), filename=u"file.docx",
                             contentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
        self.assertEqual(extract_text(docx), u"hello world\ntext\nend\n")

        # --- the quotes stored as xml entities, as appy/POD writes them ---
        escaped = odt_file(tag(1).replace(u'"', u"&quot;"), u"l&apos;essai")
        self.assertEqual(extract_text(escaped), tag(1) + u"\nl'essai\n")
        self.assertEqual(get_tag_ids(escaped), ([1], 0, []))

        # --- a real pdf produced by LibreOffice: its embedded fonts defeat PyPDF2 ---
        with open(os.path.join(TESTS_DIR, "signer_tags.pdf"), "rb") as fh:
            real_pdf = NamedBlobFile(data=fh.read(), filename=u"signer_tags.pdf", contentType="application/pdf")
        self.assertIn(tag(1) + u"\n" + tag(2), extract_text(real_pdf))
        self.assertEqual(get_tag_ids(real_pdf), ([1, 2], 0, []))

        # --- unreadable: no file, no data, unsupported type, corrupt data ---
        self.assertEqual(extract_text(None), u"")
        self.assertEqual(extract_text(NamedBlobFile(data="", filename=u"f.pdf", contentType="application/pdf")), u"")
        self.assertEqual(
            extract_text(NamedBlobFile(data="plain text", filename=u"f.txt", contentType="text/plain")), u""
        )
        self.assertEqual(
            extract_text(NamedBlobFile(data="not a pdf", filename=u"f.pdf", contentType="application/pdf")), u""
        )
        self.assertEqual(extract_text(NamedBlobFile(data="not a zip", filename=u"f.odt",
                                                    contentType=ODT_CONTENT_TYPE)), u"")
        # corrupt files: the user is told to report the extraction error
        self.assertEqual([m.type for m in IStatusMessage(self.request).show()], [u"error", u"error"])

        # --- a hanging pdftotext is killed after PDFTOTEXT_TIMEOUT seconds ---
        hanging = pdf_file(u"hello world")
        real_popen = subprocess.Popen
        with patch("imio.esign.acroform.PDFTOTEXT_TIMEOUT", 0.1), patch(
            "imio.esign.acroform.subprocess.Popen", side_effect=lambda cmd, **kw: real_popen(["sleep", "10"], **kw)
        ), patch("imio.esign.acroform.logger.exception") as exception:
            self.assertEqual(extract_text(hanging), u"")
        self.assertEqual(exception.call_count, 1)
        # the user is told to report the extraction error
        messages = IStatusMessage(self.request).show()
        self.assertEqual(len(messages), 1)
        self.assertEqual(messages[0].type, u"error")

        # --- pdftotext cannot be run (OSError) ---
        with patch("imio.esign.acroform.PDFTOTEXT", "not-installed-pdftotext"), patch(
            "imio.esign.acroform.logger.exception"
        ) as exception:
            self.assertEqual(extract_text(hanging), u"")
        self.assertIn("Cannot run", exception.call_args[0][0])
        self.assertEqual([m.type for m in IStatusMessage(self.request).show()], [u"error"])

    def test_get_tag_ids(self):
        """Signer numbers come in document order, seal tags are counted, malformed tags are listed."""
        self.assertEqual(get_tag_ids(pdf_file(u"no tag here")), ([], 0, []))
        self.assertEqual(get_tag_ids(pdf_file(tag(2), tag(1))), ([2, 1], 0, []))
        self.assertEqual(get_tag_ids(odt_file(tag(1), tag(1))), ([1, 1], 0, []))
        self.assertEqual(get_tag_ids(odt_file(tag(10))), ([10], 0, []))

        # --- the seal tag, alone, beside a signer and twice ---
        self.assertEqual(get_tag_ids(odt_file(seal_tag())), ([], 1, []))
        self.assertEqual(get_tag_ids(pdf_file(tag(1), seal_tag())), ([1], 1, []))
        self.assertEqual(get_tag_ids(odt_file(seal_tag(), seal_tag())), ([], 2, []))

        # --- a brace after the closing #}} is plain text, not part of the tag ---
        self.assertEqual(get_tag_ids(odt_file(tag(1) + u"}")), ([1], 0, []))

        # --- an opening marker out of a complete tag is malformed, not plain text ---
        unclosed = u'{{#"ID":"Signer1","Size":{"Height":"70","Width":"200"}#}'
        self.assertEqual(get_tag_ids(pdf_file(unclosed)), ([], 0, [unclosed]))
        self.assertEqual(get_tag_ids(odt_file(tag(2), unclosed, u"text")), ([2], 0, [unclosed]))
        self.assertEqual(get_tag_ids(odt_file(u'{{#"ID":"Signer1"}}text')), ([], 0, [u'{{#"ID":"Signer1"}}']))

        # --- a tag wrapped over lines is malformed, its first line is listed ---
        wrapped = (u'{{#"ID":"Signer1","Size":{"Height":"70",', u'"Width":"200"}#}}')
        self.assertEqual(get_tag_ids(pdf_file(*wrapped)), ([], 0, [wrapped[0]]))
        self.assertEqual(get_tag_ids(odt_file(*wrapped)), ([], 0, [wrapped[0]]))

        # --- malformed tags are listed apart, the valid ones are still read ---
        for malformed in (
            u'{{#"ID":"Signer1","Size"{"Height":"70","Width":"200"}#}}',  # not json
            u'{{#"ID":"SIGNER1","SIZE":{"HEIGHT":"70","WIDTH":"200"}#}}',
            u'{{#"ID":"Signer1"#}}',
            u'{{#"ID":"Signer1","Size":{"Height":"70"}#}}',
            u'{{#"ID":"Signer1","Size":{"Height":"70","Width":"200"},"Page":"1"#}}',
            u'{{#"ID":"WRONG","Size":{"Height":"70","Width":"200"}#}}',
            tag(0),
            u'{{#"ID":"Signer01","Size":{"Height":"70","Width":"200"}#}}',
            u'{{#"ID":"Signer1","Size":{"Height":70,"Width":"200"}#}}',
            u'{{#"ID":"Signer1","Size":{"Height":"7O","Width":"200"}#}}',
            u'{{#"ID":"Signer1","Size":"70x200"#}}',
            u'{{#"ID":"Signer 1","Size":{"Height":"70","Width":"200"}#}}',
        ):
            self.assertEqual(get_tag_ids(odt_file(malformed, tag(2))), ([2], 0, [malformed]))

    def test_validate_signer_numbers(self):
        """No tag is valid; a complete set is valid; duplicate, unknown and missing are errors."""
        # --- no tag at all is always valid ---
        self.assertEqual(validate_signer_numbers([], 2), [])
        self.assertEqual(validate_signer_numbers([], 0), [])

        # --- one tag per signer, any order ---
        self.assertEqual(validate_signer_numbers([1, 2], 2), [])
        self.assertEqual(validate_signer_numbers([2, 1], 2), [])

        # --- the same signer twice ---
        errors = validate_signer_numbers([1, 1, 2], 2)
        self.assertEqual(len(errors), 1)
        self.assertIn(u"is present ${count} times", errors[0])
        self.assertEqual(errors[0].mapping, {"nb": 1, "count": 2})

        # --- a signer that does not exist ---
        errors = validate_signer_numbers([1, 2, 3], 2)
        self.assertEqual(len(errors), 1)
        self.assertIn(u"but ${count} signer(s) are defined", errors[0])
        self.assertEqual(errors[0].mapping, {"nb": 3, "count": 2})

        # --- an incomplete set ---
        errors = validate_signer_numbers([1], 2)
        self.assertEqual(len(errors), 1)
        self.assertIn(u"is missing", errors[0])
        self.assertEqual(errors[0].mapping, {"nb": 2})

        # --- a tag while no signer is defined ---
        errors = validate_signer_numbers([1], 0)
        self.assertEqual(len(errors), 1)
        self.assertEqual(errors[0].mapping, {"nb": 1, "count": 0})

        # --- all or nothing: another tag, like the seal one, requires every signer tag ---
        errors = validate_signer_numbers([], 2, tagged=True)
        self.assertEqual([error.mapping for error in errors], [{"nb": 1}, {"nb": 2}])
        self.assertEqual(validate_signer_numbers([], 0, tagged=True), [])

    def test_validate_seal_count(self):
        """No seal tag is valid; one is valid with a seal; more than one and no seal are errors."""
        # --- no seal tag at all is always valid ---
        self.assertEqual(validate_seal_count(0, True), [])
        self.assertEqual(validate_seal_count(0, False), [])

        # --- exactly one tag while a seal is defined ---
        self.assertEqual(validate_seal_count(1, True), [])

        # --- the tag while no seal is defined ---
        errors = validate_seal_count(1, False)
        self.assertEqual(len(errors), 1)
        self.assertIn(u"no seal is defined", errors[0])

        # --- the tag several times ---
        errors = validate_seal_count(2, True)
        self.assertEqual(len(errors), 1)
        self.assertIn(u"is present ${count} times", errors[0])
        self.assertEqual(errors[0].mapping, {"count": 2})

        # --- several tags and no seal: only the missing seal is reported ---
        errors = validate_seal_count(2, False)
        self.assertEqual(len(errors), 1)
        self.assertIn(u"no seal is defined", errors[0])

        # --- all or nothing: another tag, like a signer one, requires the seal tag of a defined seal ---
        self.assertEqual(validate_seal_count(0, True, tagged=True), [u"The seal tag is missing."])
        self.assertEqual(validate_seal_count(0, False, tagged=True), [])

    def test_check_tags(self):
        """All or nothing: one tag requires every signer tag and the seal one, unused signer tags do not count."""
        # --- a seal tag alone, 2 signers ---
        self.assertEqual(len(check_tags([], 1, [], 2, seal=True)), 2)
        # --- signer tags without the seal tag of a defined seal ---
        self.assertEqual(check_tags([1, 2], 0, [], 2, seal=True), [u"The seal tag is missing."])
        # --- signer tags unused (no acroform): the seal tag is not required ---
        self.assertEqual(check_tags([1, 2], 0, [], None, seal=True), [])
        # --- no tag at all ---
        self.assertEqual(check_tags([], 0, [], 2, seal=True), [])

    def test_check_file(self):
        """The errors of the file field of a content object."""
        self.annex.file = pdf_file(tag(1), tag(2))
        self.assertEqual(check_file(self.annex, 2), [])
        self.assertEqual(len(check_file(self.annex, 1)), 1)
        self.assertEqual(check_file(self.folder, 2), [])  # no file field at all

        # --- the signature tags are ignored when nb_signers is None ---
        self.assertEqual(check_file(self.annex, None), [])

        # --- the seal tag, with and without a seal on the container ---
        self.annex.file = pdf_file(tag(1), seal_tag())
        self.assertEqual(check_file(self.annex, 1, True), [])
        self.assertEqual(len(check_file(self.annex, 1, False)), 1)

        # --- a wrong signature tag and a wrong seal tag are both reported ---
        self.assertEqual(len(check_file(self.annex, 2, False)), 2)

        # --- a malformed tag is reported, even when the signature tags are ignored ---
        self.annex.file = pdf_file(u'{{#"ID":"Signer1"#}}')
        errors = check_file(self.annex, None)
        self.assertEqual(len(errors), 1)
        self.assertEqual(errors[0].mapping, {"tag": u'{{#"ID":"Signer1"#}}'})

    def test_get_session_acroform_errors(self):
        """Session files are checked against the number of signers of their session."""
        self.annex.file = pdf_file(tag(1))
        session_id, _session = add_files_to_session(self.signers, (self.annex.UID(),))[-1]

        # --- unknown session ---
        self.assertEqual(get_session_acroform_errors(9999), OrderedDict())

        # --- one tag but two signers: the missing one is reported ---
        errors = get_session_acroform_errors(session_id)
        self.assertEqual(list(errors.keys()), [self.annex.UID()])
        obj, context_uid, messages = errors[self.annex.UID()]
        self.assertEqual(obj, self.annex)
        self.assertEqual(context_uid, self.folder.UID())
        self.assertEqual(len(messages), 1)

        # --- a complete set of tags: nothing reported ---
        self.annex.file = pdf_file(tag(1), tag(2))
        self.assertEqual(get_session_acroform_errors(session_id), OrderedDict())

        # --- the seal tag is checked against the seal of the session ---
        self.annex.file = pdf_file(tag(1), tag(2), seal_tag())
        self.assertEqual(len(get_session_acroform_errors(session_id)), 1)  # this session has no seal
        sealed_id, _sealed = add_files_to_session(self.signers, (self.annex.UID(),), seal=True)[-1]
        self.assertEqual(get_session_acroform_errors(sealed_id), OrderedDict())
        self.annex.file = pdf_file(tag(1), tag(2), seal_tag(), seal_tag())
        self.assertEqual(len(get_session_acroform_errors(sealed_id)), 1)

        # --- without acroform the signer tags are not checked, malformed and seal tags still are ---
        no_acroform_id, _no_acroform = add_files_to_session(self.signers, (self.annex.UID(),), acroform=False)[-1]
        self.annex.file = pdf_file(tag(1))
        self.assertEqual(get_session_acroform_errors(no_acroform_id), OrderedDict())
        self.annex.file = pdf_file(tag(1), seal_tag())
        self.assertEqual(len(get_session_acroform_errors(no_acroform_id)), 1)  # this session has no seal
        self.annex.file = pdf_file(tag(1), u'{{#"ID":"Signer2"#}}')
        self.assertEqual(len(get_session_acroform_errors(no_acroform_id)), 1)  # malformed tag

    def test_get_file_acroform_tags(self):
        """Tags are stored with the md5 of the file in its annotation, the file is only read
        again when it changed, the stored tags are trusted with stored=True."""
        self.annex.file = pdf_file(tag(1), seal_tag(), u'{{#"ID":"Signer2"#}}')
        expected = {
            "md5": get_nbf_md5(self.annex.file),
            "signers": [1],
            "seals": 1,
            "malformed": [u'{{#"ID":"Signer2"#}}'],
        }
        self.assertEqual(get_file_acroform_tags(self.annex), expected)
        self.assertEqual(IAnnotations(self.annex)["imio.esign"], {"acroform_tags": expected})
        # same file: not read again
        with patch("imio.esign.acroform.get_tag_ids") as mock_get_tag_ids:
            self.assertEqual(get_file_acroform_tags(self.annex), expected)
        self.assertFalse(mock_get_tag_ids.called)
        # file changed: the stored tags are trusted with stored=True, read again otherwise
        self.annex.file = pdf_file(tag(1), tag(2))
        self.assertEqual(get_file_acroform_tags(self.annex, stored=True), expected)
        tags = get_file_acroform_tags(self.annex)
        self.assertEqual((tags["signers"], tags["seals"], tags["malformed"]), ([1, 2], 0, []))
        self.assertEqual(IAnnotations(self.annex)["imio.esign"]["acroform_tags"], tags)
        # nothing stored yet: the file is read with stored=True too
        del IAnnotations(self.annex)["imio.esign"]
        self.assertEqual(get_file_acroform_tags(self.annex, stored=True)["signers"], [1, 2])
        # no file: nothing found, nothing stored
        self.assertEqual(
            get_file_acroform_tags(self.folder), {"md5": None, "signers": [], "seals": 0, "malformed": []})
        self.assertNotIn("imio.esign", IAnnotations(self.folder))

    def test_get_session_acroform_errors_stored(self):
        """With stored=True, the tags stored on the files are checked against the session
        signers and seal, the files are not read, files without stored tags are read."""
        self.annex.file = pdf_file(tag(1))
        session_id, session = add_files_to_session(self.signers, (self.annex.UID(),))[-1]
        self.assertEqual(len(get_session_acroform_errors(session_id, stored=True)), 1)  # read and stored
        self.assertEqual(IAnnotations(self.annex)["imio.esign"]["acroform_tags"]["signers"], [1])
        # the file changed without updating the stored tags: stored and live results differ
        self.annex.file = pdf_file(tag(1), tag(2))
        with patch("imio.esign.acroform.get_tag_ids") as mock_get_tag_ids:
            errors = get_session_acroform_errors(session_id, stored=True)
        self.assertFalse(mock_get_tag_ids.called)
        self.assertEqual(len(errors[self.annex.UID()][2]), 1)
        # errors depend on the session signers, not stored with the tags
        session["signers"] = session["signers"][:1]
        self.assertEqual(get_session_acroform_errors(session_id, stored=True), OrderedDict())
        session["signers"] = session["signers"] * 2
        # live check: the file is read again, its stored tags are updated
        self.assertEqual(get_session_acroform_errors(session_id), OrderedDict())
        self.assertEqual(get_session_acroform_errors(session_id, stored=True), OrderedDict())

    def test_format_errors(self):
        """The summary names each file and its messages."""
        messages = validate_signer_numbers([1], 2)
        summary = format_errors(u"Folder 0 - Annex 0", messages, self.request)
        self.assertEqual(summary, u"The signature tag of Signer2 is missing: Folder 0 - Annex 0")

    def test_join_errors(self):
        """Messages on one line, without the final period, to be followed by ": " and the file."""
        self.assertEqual(join_errors([u"First error.", u"Second error."]), u"First error. Second error")
        self.assertEqual(join_errors([u"No period"]), u"No period")
        self.assertEqual(join_errors([]), u"")
