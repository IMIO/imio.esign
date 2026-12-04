# -*- coding: utf-8 -*-
"""Performance tests, the timings are displayed, not checked."""
from collective.documentviewer.settings import GlobalSettings
from collective.iconifiedcategory.utils import calculate_category_id
from imio.esign.acroform import _pdf_text
from imio.esign.config import set_esign_registry_check_annexes_tags_outside_session
from imio.esign.tests.base import BaseEsignTest
from imio.esign.tests.base import tag
from imio.helpers.testing import testing_logger
from io import BytesIO
from mock import patch
from plone import api
from plone.namedfile.file import NamedBlobFile
from Products.statusmessages.interfaces import IStatusMessage
from reportlab.pdfgen import canvas
from timeit import default_timer


logger = testing_logger("imio.esign: testing")
LINE = u"Lorem ipsum dolor sit amet, consectetur adipiscing elit, sed do eiusmod tempor incididunt ut labore."


def multi_pages_pdf_data(pages, lines_per_page=50):
    """Return the data of a pdf of p_pages pages full of text, the last one holding the tag of Signer1."""
    buf = BytesIO()
    pdf = canvas.Canvas(buf)
    for page in range(pages):
        y = 800
        for line in range(lines_per_page):
            pdf.drawString(30, y, u"{} {}".format(line, LINE))
            y -= 15
        if page == pages - 1:
            pdf.drawString(30, y, tag(1))
        pdf.showPage()
    pdf.save()
    return buf.getvalue()


class TestPerformances(BaseEsignTest):
    """Time consuming actions, with the time spent displayed."""

    def setUp(self):
        super(TestPerformances, self).setUp()
        self.category = self.portal["annexes_types"]["annexes"]["to_sign"]
        # to_sign/signed are only managed when signing is activated on the category group
        self.portal["annexes_types"]["annexes"].signed_activated = True
        # the preview conversion is done asynchronously in production, here it would hide the time measured
        GlobalSettings(self.portal).auto_convert = False

    def _add_annexes(self, element_id, number_of_annexes, data):
        """Create an element holding p_number_of_annexes annexes to sign with a file holding p_data.

        :return: the time spent to create the annexes, the number of pdftotext calls and their time
        """
        element = api.content.create(container=self.portal, type="Folder", id=element_id, title=element_id)
        timings = {"calls": 0, "time": 0.0}

        def timed_pdf_text(pdf_data):
            start = default_timer()
            try:
                return _pdf_text(pdf_data)
            finally:
                timings["calls"] += 1
                timings["time"] += default_timer() - start

        category_id = calculate_category_id(self.category)
        with patch("imio.esign.acroform._pdf_text", side_effect=timed_pdf_text):
            start = default_timer()
            for i in range(number_of_annexes):
                api.content.create(
                    container=element,
                    type="annex",
                    id="annex{}".format(i),
                    title=u"Annex {}".format(i),
                    content_category=category_id,
                    scan_id="0123456100{:05d}".format(i),
                    file=NamedBlobFile(data=data, filename=u"annex{}.pdf".format(i), contentType="application/pdf"),
                )
            total = default_timer() - start
        IStatusMessage(self.request).show()  # consume the acroform tags messages
        return total, timings["calls"], timings["time"]

    def test_add_annexes_check_annexes_tags_outside_session(self):
        """Create an element with 50 annexes to sign of 5 pages, the acroform tags of the files are read
        by pdftotext when the check_annexes_tags_outside_session setting is enabled, not when disabled."""
        number_of_annexes, pages = 50, 5
        data = multi_pages_pdf_data(pages)
        results = []
        for enabled in (True, False):
            set_esign_registry_check_annexes_tags_outside_session(enabled)
            total, calls, pdftotext_time = self._add_annexes(
                "element-{}".format("checked" if enabled else "not-checked"), number_of_annexes, data
            )
            self.assertEqual(calls, number_of_annexes if enabled else 0)
            results.append((enabled, total, calls, pdftotext_time))

        logger.info("Created an element with %d annexes to sign of %d pages (%d bytes):",
                    number_of_annexes, pages, len(data))
        for enabled, total, calls, pdftotext_time in results:
            logger.info(
                "  check_annexes_tags_outside_session %s: %.2fs (%.3fs per annex), "
                "including %d pdftotext calls, %.2fs (%.3fs per call)",
                "enabled" if enabled else "disabled", total, total / number_of_annexes,
                calls, pdftotext_time, pdftotext_time / calls if calls else 0.0,
            )
        logger.info("  difference: %.2fs (%.3fs per annex)",
                    results[0][1] - results[1][1], (results[0][1] - results[1][1]) / number_of_annexes)
