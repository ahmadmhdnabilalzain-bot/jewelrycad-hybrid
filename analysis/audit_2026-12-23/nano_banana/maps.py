import base64,json,sys,urllib.request,urllib.error,time
from concurrent.futures import ThreadPoolExecutor
U="https://generativelanguage.googleapis.com/v1beta/models/gemini-nano-banana-3:generateContent"
J=" The object is one piece of fine jewelry on a plain background. Treat polished metal and gemstones as opaque matte surfaces: read their true shape, not the reflections in them. Keep every edge, opening, prong and stone exactly where it is in the image."
N="Generate a camera-space 3D surface normal map aligned 1:1 with every pixel of this image (+x right, +y up, +z toward viewer; R = (1 - nx)/2 * 255, G = (1 + ny)/2 * 255, B = (1 + nz)/2 * 255): camera-facing (+Z) is light blue (128, 128, 255), left-facing (-X) is pinkish red (255, 128, 128), right-facing (+X) is teal (0, 128, 128), upward-facing (+Y) is light green (128, 255, 128), downward-facing (-Y) is purple (128, 0, 128), tilted up+camera is pale cyan (128, 218, 218), tilted left+camera is orchid pink (218, 128, 218), and tilted right+camera is medium blue (37, 128, 218), blending smoothly across curves while stripping away all lighting, shadows, and textures. Predict the 3D surface normals of the jewelry only and fill the background with solid black."+J
D="Produce a relative depth map of this image in pure grayscale, aligned 1:1 with every pixel: the point of the jewelry nearest to the camera is white (255), the point of the jewelry farthest from the camera is dark gray (40), and every point between them has a brightness that falls linearly with its distance from the camera. Blend depth smoothly without original colors, textures, or shadows. Fill the background with solid black (0)."+J
jobs=[('normal_'+n,n,N) for n in('rg193','rg230','neck')]+[('depth_'+n,n,D) for n in('rg193','rg230','neck')]
def run(j):
    out,n,p=j; b=base64.b64encode(open(f'in_{n}.png','rb').read()).decode()
    body={"contents":[{"role":"user","parts":[{"inlineData":{"mimeType":"image/png","data":b}},{"text":p}]}],"generationConfig":{"responseModalities":["IMAGE"],"imageConfig":{"imageSize":"2K","aspectRatio":"1:1"},"thinkingConfig":{"thinkingLevel":"high"}}}
    t=time.time()
    try: d=json.loads(urllib.request.urlopen(urllib.request.Request(U,json.dumps(body).encode(),{"Content-Type":"application/json"}),timeout=400).read())
    except urllib.error.HTTPError as e: return out,e.code,e.read()[:300].decode()
    u=d['usageMetadata']; c=u.get('promptTokenCount',0)*1.5e-6+u.get('thoughtsTokenCount',0)*7.5e-6+u.get('candidatesTokenCount',0)*30e-6
    for q in d['candidates'][0].get('content',{}).get('parts',[]):
        if 'inlineData' in q and not q.get('thought'): open(out+'.img','wb').write(base64.b64decode(q['inlineData']['data']))
    return out,round(time.time()-t),'s $%.3f'%c,d['candidates'][0].get('finishReason')
if __name__=='__main__':
    with ThreadPoolExecutor(7) as ex:
        for r in ex.map(run,[j for j in jobs if not sys.argv[1:] or j[0] in sys.argv[1:]]): print(*r,flush=True)
