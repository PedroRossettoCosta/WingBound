"""Headless Blender: draw frames saved by tools/mocap/play_sword_set.py as a sheet (.png) or a video (.mp4).

    blender -b --factory-startup --python tools/blender/render_set.py -- in.npz out.png|out.mp4 side|left|front|game|top cols frames|all:step [w h]

Box figure: right side red, left side blue. The camera follows the character; grid squares are 1 stud.
"""
import bpy, sys, math, os, tempfile
import numpy as np
from mathutils import Matrix,Vector
a=sys.argv[sys.argv.index("--")+1:]
d=np.load(a[0]); out,view,cols,fr=a[1],a[2],int(a[3]),a[4]
W,H=(int(a[5]),int(a[6])) if len(a)>6 else (300,300)
n=len(d["p"]); F=list(range(0,n,int(fr[4:]))) if fr.startswith("all:") else [int(x) for x in fr.split(",")]
bpy.ops.wm.read_factory_settings(use_empty=True); sc=bpy.context.scene
C=Matrix(((1,0,0),(0,0,-1),(0,1,0)))  # roblox (x,y,z)->blender (x,-z,y)
SZ={"UpperTorso":(1.9,1.65,.95),"LowerTorso":(1.9,.45,.95),"Head":(1.1,1.15,1.1),"UpperArm":(.8,1.15,.8),"LowerArm":(.75,1.1,.75),"Hand":(1,.3,1),"UpperLeg":(.9,1.25,.9),"LowerLeg":(.85,1.2,.85),"Foot":(.85,.3,1.05)}
col={"Right":(.85,.3,.2,1),"Left":(.2,.4,.85,1),"":(.75,.7,.6,1)}
obs={}
def box(name,s,c,off=(0,0,0)):
    bpy.ops.mesh.primitive_cube_add(size=1); o=bpy.context.object; o.name=name
    for v in o.data.vertices: v.co=Vector((v.co.x*s[0]+off[0],v.co.y*s[1]+off[1],v.co.z*s[2]+off[2]))
    o.color=c; o.rotation_mode="QUATERNION"; return o
for nme in d["names"]:
    if nme=="HumanoidRootPart": continue
    if nme=="Sword":
        obs[nme]=[box("blade",(.084,3.96,.36),(.95,.95,1,1),(0,-2.75,0)),box("guard",(.15,.11,1.14),(.9,.7,.1,1),(0,-.714,0)),box("hnd",(.2,1.4,.2),(.2,.1,.05,1),(0,.04,0)),box("pommel",(.26,.22,.21),(.9,.7,.1,1),(0,.81,0))]; continue
    side="Right" if nme.startswith("Right") else "Left" if nme.startswith("Left") else ""
    k=nme.replace("Right","").replace("Left",""); obs[nme]=[box(nme,SZ[k],col[side])]
    if nme=="Head": obs[nme].append(box("face",(.7,.25,.1),(.05,.05,.05,1),(0,.1,-.55)))
bpy.ops.mesh.primitive_plane_add(size=44,location=(0,0,-3.2)); g=bpy.context.object; g.color=(.25,.35,.25,1)
for i in range(-20,21):
    for o in (box("l",(40,.01,.03),(.12,.18,.12,1)),box("l",(.03,.01,40),(.12,.18,.12,1))): o.location=(0,i,-3.19) if o.dimensions.x>1 or True and o.data.vertices[0].co.x<-1 else (i,0,-3.19); o.rotation_quaternion=C.to_quaternion()
cam=bpy.data.objects.new("c",bpy.data.cameras.new("c")); sc.collection.objects.link(cam); sc.camera=cam
def look(p,t): cam.location=p; cam.rotation_euler=(Vector(t)-Vector(p)).to_track_quat("-Z","Y").to_euler()
V={"side":((13,1.5,.8),(0,1.5,-.3)),"left":((-13,1.5,.8),(0,1.5,-.3)),"front":((2,13,1),(0,0,-.3)),"game":((2.2,-11,3.2),(.9,2,0)),"top":((0,1,15),(0,1.01,0))}
look(*V[view]); cam.data.lens=38 if view!="game" else 30
sc.render.engine="BLENDER_WORKBENCH"; s=sc.display.shading; s.light="STUDIO"; s.color_type="OBJECT"; s.show_shadows=True; s.show_cavity=True
sc.render.resolution_x,sc.render.resolution_y=W,H; sc.render.film_transparent=False
wd=bpy.data.worlds.new("w"); sc.world=wd; s.background_type="VIEWPORT"; s.background_color=(.55,.65,.75)
tx=bpy.data.curves.new("t","FONT"); to=bpy.data.objects.new("t",tx); sc.collection.objects.link(to); to.parent=cam; to.location=(-1.25,1.05 if W==H else .55,-3.2) ; tx.size=.18; to.color=(0,0,0,1)
def pose(i):
    for k,nme in enumerate(d["names"]):
        if nme not in obs: continue
        m=C@Matrix(d["r"][i,k].tolist()); q=m.to_quaternion(); p=C@Vector(d["p"][i,k].tolist())
        for o in obs[nme]: o.rotation_quaternion=q; o.location=p
    if "z" in d: cam.location=Vector(V[view][0])+Vector((0,-float(d["z"][i]),0))
    tx.body=str(d["labels"][i])
tmp=tempfile.mkdtemp()
if out.endswith(".mp4"):
    sc.render.image_settings.media_type="VIDEO"; sc.render.image_settings.file_format="FFMPEG"; sc.render.ffmpeg.format="MPEG4"; sc.render.ffmpeg.codec="H264"; sc.render.ffmpeg.constant_rate_factor="HIGH"
    sc.render.fps=60; sc.render.filepath=out; sc.frame_start=0; sc.frame_end=len(F)-1
    bpy.app.handlers.frame_change_pre.append(lambda sc,*x: pose(F[min(sc.frame_current,len(F)-1)]))
    bpy.ops.render.render(animation=True)
else:
    rows=math.ceil(len(F)/cols); S=np.ones((rows*H,cols*W,4),np.float32)
    for n_,i in enumerate(F):
        pose(i); sc.render.filepath=os.path.join(tmp,"f.png"); bpy.ops.render.render(write_still=True)
        im=bpy.data.images.load(sc.render.filepath,check_existing=False); px=np.empty(W*H*4,np.float32); im.pixels.foreach_get(px); bpy.data.images.remove(im)
        r,c=divmod(n_,cols); S[(rows-1-r)*H:(rows-r)*H,c*W:(c+1)*W]=px.reshape(H,W,4)
    im=bpy.data.images.new("s",cols*W,rows*H); im.pixels.foreach_set(S.ravel()); im.filepath_raw=out; im.file_format="PNG"; im.save()
print("DONE",out)
