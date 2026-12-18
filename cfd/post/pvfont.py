"""
ParaView fonts — all text in the figures in Times New Roman

- VTK's built-in 'Times' is a substitute typeface (Nimbus Roman)
- FontFamily='File' with `fonts/times.ttf` for the real typeface; built-in 'Times' when the file is missing
"""
import os

_HERE = os.path.dirname(os.path.abspath(__file__))
TIMES = os.environ.get("TTF_PATH", os.path.join(_HERE, "..", "..", "fonts", "times.ttf"))
_HAVE = os.path.exists(TIMES)


def serif(disp, prefixes=("",)):
    """Times for a Text/AnnotateTime display or a ScalarBar

    - ScalarBar has separate Title and Label settings -> passed as prefixes
    """
    for p in prefixes:
        try:
            if _HAVE:
                setattr(disp, p + "FontFamily", "File")
                setattr(disp, p + "FontFile", os.path.abspath(TIMES))
            else:
                setattr(disp, p + "FontFamily", "Times")
        except Exception as e:      # proxies without the property skipped silently
            print(f"[pvfont] {p}FontFamily 설정 실패: {e}", flush=True)


def scalarbar(sb):
    serif(sb, ("Title", "Label"))
