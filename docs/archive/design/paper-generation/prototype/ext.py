import sys,os
sys.path.insert(0,sys.argv[1])
from pypdf import PdfReader
out=sys.argv[2]
for p in sys.argv[3:]:
    try:
        r=PdfReader(p); t="\n\f\n".join((pg.extract_text() or "") for pg in r.pages)
    except Exception as e:
        t="ERR "+repr(e)
    open(os.path.join(out,os.path.basename(p)[:-4]+".txt"),"w").write(t)
    print(os.path.basename(p),len(r.pages),len(t))
