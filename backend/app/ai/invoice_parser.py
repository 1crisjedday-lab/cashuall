from decimal import Decimal
import json
import logging
import re
from typing import List, Optional

from google.genai import types
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.ai.gemini_client import get_gemini_client
from app.core.config import get_settings
from app.core.exceptions import ValidationDomainError
from app.core.security import AuthContext
from app.models.inventory import Product
from app.repositories.inventory_repo import InventoryRepository
from app.schemas.intelligence import InvoiceInterpretResponse, ParsedInvoiceItem

logger = logging.getLogger(__name__)

ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/jpg", "image/png", "image/webp"}


class _GeminiInvoiceLine(BaseModel):
    raw_name: str
    quantity: int = 1
    unit_cost: float = 0.0
    confidence: float = 0.7


class _GeminiInvoiceSchema(BaseModel):
    supplier_name: Optional[str] = None
    invoice_number: Optional[str] = None
    issue_date: Optional[str] = None
    total_detected: Optional[float] = None
    items: List[_GeminiInvoiceLine] = []
    warnings: List[str] = []


class InvoiceParserService:
    """Interpreta texto OCR o imágenes de facturas sin guardar automáticamente."""

    def __init__(self, db: Session):
        self.db = db
        self.inv_repo = InventoryRepository(db)
        self.settings = get_settings()

    def interpret_ocr_text(
        self, auth: AuthContext, ocr_text: str
    ) -> InvoiceInterpretResponse:
        cleaned = ocr_text.strip()
        if len(cleaned) < 5:
            raise ValidationDomainError(
                "El texto extraído del comprobante es demasiado corto o ilegible."
            )

        products = self.inv_repo.list_products(auth.business_id, include_inactive=False)
        client = get_gemini_client()

        if client is not None:
            try:
                return self._parse_with_gemini_text(
                    client, auth.business.currency, cleaned, products
                )
            except Exception as exc:
                logger.warning("Error interpretando factura con Gemini: %s", exc)

        return self._parse_with_regex_fallback(
            auth.business.currency, cleaned, products
        )

    def interpret_image_bytes(
        self, auth: AuthContext, content_type: str, data: bytes
    ) -> InvoiceInterpretResponse:
        if content_type.lower() not in ALLOWED_IMAGE_TYPES:
            raise ValidationDomainError(
                "Formato de imagen no válido. Usa JPG, PNG o WEBP."
            )
        max_bytes = self.settings.MAX_INVOICE_IMAGE_MB * 1024 * 1024
        if len(data) == 0 or len(data) > max_bytes:
            raise ValidationDomainError(
                f"La imagen debe pesar entre 1 byte y {self.settings.MAX_INVOICE_IMAGE_MB} MB."
            )

        products = self.inv_repo.list_products(auth.business_id, include_inactive=False)
        client = get_gemini_client()
        if client is None:
            return InvoiceInterpretResponse(
                currency=auth.business.currency,
                items=[],
                warnings=[
                    "GEMINI_API_KEY no está configurada en el backend. "
                    "Envía el texto OCR extraído por ML Kit en el dispositivo o configura GEMINI_API_KEY para analizar imágenes directamente."
                ],
                requires_confirmation=True,
                mode="demo_requires_ocr_or_key",
            )

        prompt = (
            "Analiza esta factura o boleta de compra de una tienda/bodega en Perú. "
            "Extrae proveedor, número de comprobante, fecha, total y cada ítem con nombre, "
            "cantidad entera y costo unitario. Si algún campo es ilegible o incompleto, agrégalo en warnings."
        )
        response = client.models.generate_content(
            model=self.settings.GEMINI_MODEL,
            contents=[
                types.Part.from_bytes(data=data, mime_type=content_type),
                prompt,
            ],
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=_GeminiInvoiceSchema,
                temperature=0.1,
            ),
        )
        parsed = _GeminiInvoiceSchema.model_validate_json(response.text)
        return self._map_to_response(
            auth.business.currency, parsed, products, mode="gemini_vision"
        )

    def _parse_with_gemini_text(
        self, client, currency: str, ocr_text: str, products: List[Product]
    ) -> InvoiceInterpretResponse:
        prompt = (
            "Extrae la información estructurada de esta factura/boleta obtenida por OCR. "
            "No inventes productos ni montos si el texto está incompleto; reporta dudas en warnings.\n\n"
            f"TEXTO OCR:\n{ocr_text}"
        )
        response = client.models.generate_content(
            model=self.settings.GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=_GeminiInvoiceSchema,
                temperature=0.1,
            ),
        )
        parsed = _GeminiInvoiceSchema.model_validate_json(response.text)
        return self._map_to_response(currency, parsed, products, mode="gemini_text")

    def _parse_with_regex_fallback(
        self, currency: str, ocr_text: str, products: List[Product]
    ) -> InvoiceInterpretResponse:
        lines = [ln.strip() for ln in ocr_text.splitlines() if ln.strip()]
        supplier_name: Optional[str] = None
        invoice_number: Optional[str] = None
        issue_date: Optional[str] = None
        total_detected: Optional[Decimal] = None
        warnings: List[str] = []

        if not self.settings.gemini_enabled:
            warnings.append(
                "Interpretación en modo respaldo local (GEMINI_API_KEY no configurada). Revisa cada campo antes de confirmar."
            )

        for ln in lines[:5]:
            if any(k in ln.lower() for k in ("distribuidora", "comercial", "sac", "s.a.c", "srl", "proveedor")):
                supplier_name = ln
                break
        if supplier_name is None and lines:
            supplier_name = lines[0][:80]

        inv_match = re.search(
            r"(?:factura|boleta|nro|n°|comprobante)[:\s#-]*([A-Z0-9]{1,5}-\d{2,10})",
            ocr_text,
            re.IGNORECASE,
        )
        if inv_match:
            invoice_number = inv_match.group(1)

        date_match = re.search(r"(\d{2}[/-]\d{2}[/-]\d{2,4})", ocr_text)
        if date_match:
            issue_date = date_match.group(1)

        total_match = re.search(
            r"(?:total|importe\s*total)[:\s]*(?:S/|PEN)?\s*(\d+(?:[.,]\d{1,2})?)",
            ocr_text,
            re.IGNORECASE,
        )
        if total_match:
            total_detected = Decimal(total_match.group(1).replace(",", "."))

        # Patrones comunes de línea de producto: "10 Arroz Costeño 5kg S/ 22.50" o "Arroz x 10 22.50"
        parsed_items: List[_GeminiInvoiceLine] = []
        pattern_qty_first = re.compile(
            r"^(\d+)\s+([A-Za-zÁÉÍÓÚÑáéíóúñ0-9\s./-]{3,60}?)\s+(?:S/\s*)?(\d+(?:[.,]\d{1,2})?)\s*$"
        )
        pattern_name_qty = re.compile(
            r"^([A-Za-zÁÉÍÓÚÑáéíóúñ0-9\s./-]{3,60}?)\s+[xX*]\s*(\d+)\s+(?:S/\s*)?(\d+(?:[.,]\d{1,2})?)\s*$"
        )

        for ln in lines:
            if any(
                skip in ln.lower()
                for skip in ("total", "subtotal", "igv", "ruc", "fecha", "factura", "boleta")
            ):
                continue
            m1 = pattern_qty_first.match(ln)
            m2 = pattern_name_qty.match(ln)
            if m1:
                qty = max(1, int(m1.group(1)))
                name = m1.group(2).strip()
                price = float(m1.group(3).replace(",", "."))
                parsed_items.append(
                    _GeminiInvoiceLine(
                        raw_name=name, quantity=qty, unit_cost=price, confidence=0.72
                    )
                )
            elif m2:
                name = m2.group(1).strip()
                qty = max(1, int(m2.group(2)))
                price = float(m2.group(3).replace(",", "."))
                parsed_items.append(
                    _GeminiInvoiceLine(
                        raw_name=name, quantity=qty, unit_cost=price, confidence=0.72
                    )
                )

        if not parsed_items:
            warnings.append(
                "No se pudieron identificar líneas de productos con claridad. Puede que el documento esté borroso o incompleto; agrega o corrige los ítems manualmente."
            )

        schema = _GeminiInvoiceSchema(
            supplier_name=supplier_name,
            invoice_number=invoice_number,
            issue_date=issue_date,
            total_detected=float(total_detected) if total_detected is not None else None,
            items=parsed_items,
            warnings=warnings,
        )
        return self._map_to_response(
            currency, schema, products, mode="demo_regex_parser"
        )

    def _map_to_response(
        self,
        currency: str,
        parsed: _GeminiInvoiceSchema,
        products: List[Product],
        mode: str,
    ) -> InvoiceInterpretResponse:
        items_out: List[ParsedInvoiceItem] = []
        for item in parsed.items:
            matched = self._match_product(item.raw_name, products)
            items_out.append(
                ParsedInvoiceItem(
                    raw_name=item.raw_name,
                    matched_product_id=matched.id if matched else None,
                    matched_product_name=matched.name if matched else None,
                    quantity=max(1, item.quantity),
                    unit_cost=Decimal(str(max(0.0, item.unit_cost))).quantize(
                        Decimal("0.01")
                    ),
                    confidence=round(min(1.0, max(0.0, item.confidence)), 2),
                    needs_review=matched is None or item.confidence < 0.8,
                )
            )

        return InvoiceInterpretResponse(
            supplier_name=parsed.supplier_name,
            invoice_number=parsed.invoice_number,
            issue_date=parsed.issue_date,
            currency=currency,
            items=items_out,
            total_detected=(
                Decimal(str(parsed.total_detected)).quantize(Decimal("0.01"))
                if parsed.total_detected is not None
                else None
            ),
            warnings=parsed.warnings,
            requires_confirmation=True,
            mode=mode,
        )

    @staticmethod
    def _match_product(raw_name: str, products: List[Product]) -> Optional[Product]:
        tokens = {t for t in re.split(r"\W+", raw_name.lower()) if len(t) >= 3}
        if not tokens:
            return None
        best_product: Optional[Product] = None
        best_score = 0.0
        for p in products:
            p_tokens = {t for t in re.split(r"\W+", p.name.lower()) if len(t) >= 3}
            if not p_tokens:
                continue
            overlap = len(tokens & p_tokens) / len(tokens | p_tokens)
            if overlap > best_score and overlap >= 0.25:
                best_score = overlap
                best_product = p
        return best_product

