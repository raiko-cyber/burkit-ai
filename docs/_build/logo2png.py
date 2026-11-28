import glob, pymupdf
for f in glob.glob("logo_*.svg") + glob.glob("icons/eagle_*.svg"):
    d = pymupdf.open(f); d[0].get_pixmap(dpi=96 if f.startswith("logo") else 288, alpha=True).save(f[:-4] + ".png")
print("ok")
