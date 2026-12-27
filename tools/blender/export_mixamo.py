"""Headless Blender: one Mixamo FBX -> the JSON format of tools/unreal/export_clips.py, for the mocap tools.

    blender -b --factory-startup --python tools/blender/export_mixamo.py -- <in.fbx> <out.json>
"""
import bpy,sys,json,math
from mathutils import Matrix
bpy.ops.wm.read_factory_settings(use_empty=True)
src,out=sys.argv[-2:]
bpy.ops.import_scene.fbx(filepath=src)
a=next(o for o in bpy.data.objects if o.type=="ARMATURE")
N={"pelvis":"Hips","spine_03":"Spine2","head":"Head","upperarm_r":"RightArm","lowerarm_r":"RightForeArm","hand_r":"RightHand","middle_01_r":"RightHandMiddle1","upperarm_l":"LeftArm","lowerarm_l":"LeftForeArm","hand_l":"LeftHand","middle_01_l":"LeftHandMiddle1","thigh_r":"RightUpLeg","calf_r":"RightLeg","foot_r":"RightFoot","ball_r":"RightToeBase","thigh_l":"LeftUpLeg","calf_l":"LeftLeg","foot_l":"LeftFoot","ball_l":"LeftToeBase"}
FL=Matrix(((1,0,0),(0,-1,0),(0,0,1)))
def ue(m):
    l,r,_=m.decompose(); p=FL@l*100; q=(FL@r.to_matrix()@FL).to_quaternion()
    return [*(round(v,3) for v in p),*(round(v,5) for v in (q.x,q.y,q.z,q.w))]
W=a.matrix_world.copy()
ref={u:ue(W@a.data.bones["mixamorig:"+b].matrix_local) for u,b in N.items()}; ref["root"]=[0,0,0,0,0,0,1]
print("REF pelvis",ref["pelvis"],"foot",ref["foot_l"],"ball",ref["ball_l"],"hand_r",ref["hand_r"])
f0,f1=map(int,a.animation_data.action.frame_range); fr=[]
for f in range(f0,f1+1):
    bpy.context.scene.frame_set(f)
    w={u:ue(a.matrix_world@a.pose.bones["mixamorig:"+b].matrix) for u,b in N.items()}; w["root"]=[0,0,0,0,0,0,1]
    fr.append({"time":(f-f0)/30,"world":w})
json.dump({"clip":"MixamoSlash","fps":30,"length":(f1-f0)/30,"bones":list(ref),"ref_world":ref,"frames":fr},open(out,"w"))
print(len(fr))
