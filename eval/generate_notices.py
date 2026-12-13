"""Generate ten explicitly fictional notices, never legal templates."""

import json
from pathlib import Path

import fitz
from PIL import Image, ImageDraw, ImageFont


def main() -> None:
    root = Path(__file__).resolve().parent / "notices"
    root.mkdir(exist_ok=True)
    for i in range(10):
        ny = i % 2 == 1
        facts = dict(
            notice_type="rent_demand" if ny else "pay_or_quit",
            issue_date="2030-01-01",
            service_date="2030-01-02",
            delivery_method="personal",
            amount_claimed=str(100 + i),
            tenant_name=f"Fictional Tenant {i}",
            landlord_name=f"Fictional Owner {i}",
            property_address=f"{900 + i} Imaginary Street, "
            + ("New York, NY 10001" if ny else "Los Angeles, CA 90012"),
            stated_reason="Synthetic nonpayment",
        )
        lines = [
            "SYNTHETIC TEST ONLY - NOT A LEGAL NOTICE",
            f"Type: {facts['notice_type']}",
            f"Tenant: {facts['tenant_name']}",
            f"Landlord: {facts['landlord_name']}",
            f"Property address: {facts['property_address']}",
            "Issue date: 2030-01-01",
            "Service date: 2030-01-02",
            "Delivery: personal",
            f"Amount: {100 + i}",
            "Reason: Synthetic nonpayment",
        ]
        stem = f"notice_{i:02d}"
        if i < 4:
            with fitz.open() as doc:
                page = doc.new_page()
                for j, line in enumerate(lines):
                    page.insert_text(
                        (40 + (j % 2) * 10 if i == 3 else 40, 50 + j * 25), line, fontsize=11
                    )
                doc.save(root / (stem + ".pdf"))
            ext = ".pdf"
        else:
            image = Image.new("RGB", (1200, 700), "white")
            draw = ImageDraw.Draw(image)
            try:
                font = ImageFont.truetype("DejaVuSans.ttf", 25)
            except OSError:
                font = ImageFont.load_default()
            for j, line in enumerate(lines):
                draw.text((40, 40 + j * 50), line, fill="black", font=font)
            if i >= 7:
                image = image.rotate(2, fillcolor="lightgray")
                ext = ".jpg"
                image.save(root / (stem + ext), quality=85)
            else:
                ext = ".pdf"
                image.save(root / (stem + ext), "PDF", resolution=150)
        (root / (stem + ".json")).write_text(
            json.dumps({"file": stem + ext, "facts": facts}, indent=2), encoding="utf-8"
        )


if __name__ == "__main__":
    main()
