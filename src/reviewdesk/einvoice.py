# Code written by Claude (AI). Idea and direction: Rubaiya.
"""Read one electronic invoice in XML, such as a German XRechnung.

The European standard EN 16931 allows two XML dialects, UBL and CII. They hold the same facts in
different places, so this file is mostly a small map: where does each dialect keep each fact?

This is a reader and not a validator. It takes the five facts the checks need. It does not say
whether the invoice follows every rule of the standard.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass

from reviewdesk.models import MAX_CELL, FileProblem, Invoice, reference_key
from reviewdesk.money import CURRENCIES, parse_plain_amount

# Rubaiya explains: Here the invoice is not a table but a set of boxes inside boxes, and each
# box has a name on it. There are two ways to pack these boxes. The map below says in which box
# to look.
UBL = "{urn:oasis:names:specification:ubl:schema:xsd:Invoice-2}Invoice"
UBL_CREDIT = "{urn:oasis:names:specification:ubl:schema:xsd:CreditNote-2}CreditNote"
CII = "{urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100}CrossIndustryInvoice"
# In the standard, the number 381 means: this is a credit note.
CREDIT_NOTE_CODE = "381"

# Long official names, and the short nicknames we use for them.
NAMESPACES = {
    "cac": "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2",
    "cbc": "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2",
    "rsm": "urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100",
    "ram": "urn:un:unece:uncefact:data:standard:ReusableAggregateBusinessInformationEntity:100",
}


@dataclass(frozen=True)
class Places:
    """Where one dialect keeps the facts."""

    number: str
    type_code: str
    supplier: str
    po_number: str
    currency: str
    total: str  # the total with VAT


PLACES = {
    # The map for the first way of packing.
    UBL: Places(
        number="cbc:ID",
        type_code="cbc:InvoiceTypeCode",
        supplier="cac:AccountingSupplierParty/cac:Party/cac:PartyLegalEntity/cbc:RegistrationName",
        po_number="cac:OrderReference/cbc:ID",
        currency="cbc:DocumentCurrencyCode",
        total="cac:LegalMonetaryTotal/cbc:TaxInclusiveAmount",
    ),
    # The map for the second way. Same facts, other boxes.
    CII: Places(
        number="rsm:ExchangedDocument/ram:ID",
        type_code="rsm:ExchangedDocument/ram:TypeCode",
        supplier="rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeAgreement/"
        "ram:SellerTradeParty/ram:Name",
        po_number="rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeAgreement/"
        "ram:BuyerOrderReferencedDocument/ram:IssuerAssignedID",
        currency="rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeSettlement/"
        "ram:InvoiceCurrencyCode",
        total="rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeSettlement/"
        "ram:SpecifiedTradeSettlementHeaderMonetarySummation/ram:GrandTotalAmount",
    ),
}


# Rubaiya explains: A bad letter can be a trick: one small word that says "copy me a million
# times" until the computer falls over. An honest invoice never needs this trick, so we send
# such a letter back.
class _NoDoctype(ET.TreeBuilder):
    """Refuse a DOCTYPE. Invoices do not need one, and attackers use it to exhaust the memory."""

    def doctype(self, name, pubid, system):
        raise FileProblem("The XML file contains a DOCTYPE, which an invoice does not need.")


def looks_like_xml(data: bytes) -> bool:
    """Decide by the content, because a file name can say anything."""
    # XML always begins with the sign "<". A table never does.
    return data.removeprefix(b"\xef\xbb\xbf").lstrip().startswith(b"<")


def read_xml_invoice(data: bytes) -> Invoice:
    """One invoice from one XML file, or a FileProblem that says what is missing."""
    try:
        # Open the biggest box.
        root = ET.fromstring(data, ET.XMLParser(target=_NoDoctype()))
    except (ET.ParseError, LookupError, ValueError) as error:
        # Our own refusal already has good words, so pass it on.
        if isinstance(error, FileProblem):
            raise
        raise FileProblem(f"The invoice file is not valid XML ({error}).") from error

    # Choose the map that fits this box.
    places = PLACES.get(root.tag)
    # A credit note is not an invoice, even if it looks like one.
    if root.tag == UBL_CREDIT or (places and _find(root, places.type_code) == CREDIT_NOTE_CODE):
        raise FileProblem("This is a credit note. Credit notes are not supported.")
    # No map fits, so we do not know this kind of box.
    if places is None:
        raise FileProblem("This XML file is not an invoice in the UBL or CII format.")

    # Without a number, nobody could find duplicates.
    number = _required(root, places.number, "invoice number")
    if not reference_key(number):
        raise FileProblem(f'The invoice number "{number}" has no letters or digits.')
    # Without a currency, 100 could be anything.
    currency = _required(root, places.currency, "currency")
    if currency not in CURRENCIES:
        raise FileProblem(f'The currency "{currency}" is not one of {", ".join(CURRENCIES)}.')
    try:
        # The total with tax, because this is what somebody would pay.
        amount = parse_plain_amount(_required(root, places.total, "total with VAT"))
    except FileProblem:
        raise
    except ValueError as error:
        raise FileProblem(f"The invoice cannot be checked: {error}.") from error
    return Invoice(
        # There is only one invoice in the file, so it is always number one.
        line=1,
        number=number,
        supplier=_required(root, places.supplier, "name of the supplier"),
        # May be missing. Then a person looks for the order.
        po_number=_find(root, places.po_number),
        amount=amount,
        currency=currency,
    )


def _find(root: ET.Element, path: str) -> str:
    """The text at one place, or an empty text."""
    # Follow the map to the box, take the text, and tidy the spaces.
    text = " ".join((root.findtext(path, "", NAMESPACES) or "").split())
    # Nobody has such a long name.
    if len(text) > MAX_CELL:
        raise FileProblem(f"A field in the XML file is longer than {MAX_CELL} characters.")
    return text


def _required(root: ET.Element, path: str, label: str) -> str:
    """The text at one place. Without it the invoice cannot be checked."""
    text = _find(root, path)
    # The box is empty or not there.
    if not text:
        raise FileProblem(f"The XML invoice has no {label}.")
    return text
