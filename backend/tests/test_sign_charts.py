from PIL import Image, ImageDraw

from ai.mixed_sign_charts import REFERENCE_DIR, chart_catalog, detect_mixed_chart
from ai.sign_charts import REFERENCES, detect_chart
from app import font, sign_image


def test_flat_chart_reads_small_faces_and_ignores_red_title_letters():
    codes = ["P.123b", "P.111b", "P.127-20", "P.131c",
             "R.122", "P.103a", "P.130", "P.106b"]
    with Image.new("RGB", (640, 440), "white") as chart:
        draw = ImageDraw.Draw(chart)
        draw.text((40, 16), "BIỂN BÁO CẤM", font=font(42), fill="#bf2226")
        for index, code in enumerate(codes):
            x = 28 + index % 4 * 150
            y = 108 + index // 4 * 160
            if code == "P.127-20":
                with sign_image("20") as sign, sign.resize((84, 84)) as tile:
                    chart.paste(tile, (x, y), tile)
            else:
                with Image.open(REFERENCES / f"{code}.webp") as sign, sign.resize((84, 84)) as tile:
                    chart.paste(tile, (x, y))
            draw.text((x + 42, y + 89), code.split(".")[1].split("-")[0],
                      font=font(12), fill="black", anchor="mt")
        detections = detect_chart(chart)
    assert detections is not None
    assert [item.code for item in detections] == codes
    assert all(item.box[1] >= 108 for item in detections)
    assert detections[2].name == "Tốc độ tối đa cho phép 20 km/h"


def test_mixed_chart_recognizes_multiple_families_without_labeling_the_title():
    codes = ["W.208", "P.102", "R.303", "I.408", "S.505a", "W.227",
             "I.409", "R.301a", "W.203a", "S.504", "W.234", "I.446"]
    catalog = chart_catalog()
    cell, columns = catalog["cell_size"], catalog["columns"]
    references = {code: (index, aspect)
                  for index, (code, _, aspect) in enumerate(catalog["signs"])}
    with (Image.new("RGB", (680, 470), "white") as chart,
          Image.open(REFERENCE_DIR / "atlas.webp") as atlas):
        ImageDraw.Draw(chart).text((40, 35), "BIỂN BÁO GIAO THÔNG", font=font(38), fill="#bc302a")
        for index, code in enumerate(codes):
            if code == "P.102":
                with Image.open(REFERENCES / "P.102.webp") as sign:
                    tile = sign.convert("RGB").resize((62, 62))
            else:
                slot, aspect = references[code]
                x, y = slot % columns * cell, slot // columns * cell
                with atlas.crop((x, y, x + cell, y + cell)) as sign:
                    tile = sign.resize((min(120, round(62 * aspect)), 62), Image.Resampling.LANCZOS)
            with tile:
                chart.paste(tile, (40 + index % 4 * 155, 112 + index // 4 * 110))
        result = detect_mixed_chart(chart, .25)
    assert result is not None
    assert sorted(item.code for item in result.detections) == sorted(codes)
    assert result.unclassified == []
