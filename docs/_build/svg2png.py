import glob, pymupdf
for f in glob.glob("icons/*.svg"):
    doc = pymupdf.open(f)
    pix = doc[0].get_pixmap(dpi=288, alpha=True)
    pix.save(f[:-4] + ".png")
print("png done")
