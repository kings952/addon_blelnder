"""Blender 5.x worker: retarget a sequence, create animation keys and save a copy."""
import argparse,json,sys
from pathlib import Path
import bpy
from mathutils import Vector
SEGMENTS={"lThighBend":(23,25),"rThighBend":(24,26),"lShin":(25,27),"rShin":(26,28),"lFoot":(27,31),"rFoot":(28,32),"lShldrBend":(11,13),"rShldrBend":(12,14),"lForearmBend":(13,15),"rForearmBend":(14,16),"lHand":(15,19),"rHand":(16,20),"abdomenLower":(23,11),"neckUpper":(11,0)}
def direction(points,pair):
    a,b=points[pair[0]],points[pair[1]]
    if min(float(a[3]),float(b[3]))<.20:raise ValueError("landmark oculto")
    va=Vector((float(a[0]),-float(a[2]),float(a[1])));vb=Vector((float(b[0]),-float(b[2]),float(b[1])))
    d=vb-va
    if d.length<1e-7:raise ValueError("segmento degenerado")
    return d.normalized()
def main():
    argv=sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
    parser=argparse.ArgumentParser();parser.add_argument("--input",required=True);parser.add_argument("--output",required=True);args=parser.parse_args(argv)
    data=json.loads(Path(args.input).read_text(encoding="utf-8"));arm=bpy.data.objects.get(data["armature_name"])
    if arm is None or arm.type!="ARMATURE":raise RuntimeError("Armature destino no existe.")
    frames=data["frames"];neutral=data["neutral"];indices=data.get("source_frame_indices",list(range(len(frames))))
    if not frames:raise RuntimeError("No hay fotogramas detectados para animar.")
    bpy.context.view_layer.objects.active=arm;arm.select_set(True)
    if arm.mode!="OBJECT":bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.mode_set(mode="POSE")
    scene=bpy.context.scene;fps=max(1,int(round(float(data.get("fps",30)))))
    scene.render.fps=fps;scene.frame_start=1;scene.frame_end=max(indices)+1 if indices else len(frames)
    action=bpy.data.actions.new("Genesis_Mocap_Final")
    if arm.animation_data is None:arm.animation_data_create()
    arm.animation_data.action=action
    rest_rot={};rest_basis={}
    for name in SEGMENTS:
        bone=arm.pose.bones.get(name)
        if bone:
            bone.rotation_mode="QUATERNION";rest_rot[name]=bone.rotation_quaternion.copy()
            rest_basis[name]=bone.bone.matrix_local.to_3x3().to_quaternion()
    neutral_dirs={}
    for name,pair in SEGMENTS.items():
        try:neutral_dirs[name]=direction(neutral,pair)
        except Exception:pass
    report={"applied":set(),"missing":set(),"skipped":0,"keyframes":0}
    for idx,points in enumerate(frames):
        frame_no=int(indices[idx])+1 if idx<len(indices) else idx+1
        scene.frame_set(frame_no)
        for name,pair in SEGMENTS.items():
            bone=arm.pose.bones.get(name)
            if bone is None:report["missing"].add(name);continue
            try:
                delta=neutral_dirs[name].rotation_difference(direction(points,pair))
                basis=rest_basis[name];local_delta=basis.inverted() @ delta @ basis
                bone.rotation_quaternion=local_delta @ rest_rot[name]
                bone.keyframe_insert(data_path="rotation_quaternion",frame=frame_no,group=name)
                report["applied"].add(name);report["keyframes"]+=4
            except (KeyError,ValueError,ZeroDivisionError):report["skipped"]+=1
    if arm.mode!="OBJECT":bpy.ops.object.mode_set(mode="OBJECT")
    scene.frame_set(1);dest=Path(args.output).resolve();dest.parent.mkdir(parents=True,exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(dest),check_existing=False)
    report["applied"]=sorted(report["applied"]);report["missing"]=sorted(report["missing"])
    Path(str(dest)+".mocap.json").write_text(json.dumps({"blend_file":str(dest),"armature":arm.name,"blender":bpy.app.version_string,"frames_detected":len(frames),"report":report},ensure_ascii=False,indent=2),encoding="utf-8")
if __name__=="__main__":main()
