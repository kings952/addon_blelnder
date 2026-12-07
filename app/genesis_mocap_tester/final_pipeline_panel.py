"""One-click final pipeline: neutral calibration, multi-person video tracking, smoothing and Blender animation."""
from __future__ import annotations
import json, os, subprocess, tempfile, threading, time
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

DEFAULT_BLENDER=r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"

class FinalPipelinePanel:
    def __init__(self,parent,blend_path,blender_path,armature_name,vision_panel):
        self.parent=parent; self.blend_path=blend_path; self.blender_path=blender_path
        self.armature_name=armature_name; self.vision_panel=vision_panel
        self.neutral=None; self._busy=False
        self.blender=tk.StringVar(value=blender_path.get().strip() or os.environ.get("BLENDER_EXECUTABLE") or DEFAULT_BLENDER)
        self.video=tk.StringVar(); self.neutral_image=tk.StringVar()
        self.alpha=tk.DoubleVar(value=0.65); self.stride=tk.IntVar(value=2)
        self.subject=tk.StringVar(value="0"); self.status=tk.StringVar(value="Selecciona el rig, calibra y procesa un vídeo.")
        self._build()

    def _build(self):
        root=ttk.Frame(self.parent,padding=12); root.pack(fill="both",expand=True)
        ttk.Label(root,text="Pipeline final · Fases 3 + 4 + 5",font=("Segoe UI",15,"bold")).pack(anchor="w")
        ttk.Label(root,text="Retargeting corporal + estabilización temporal + animación/keyframes. El .blend original nunca se sobrescribe.",wraplength=1050).pack(anchor="w",pady=6)
        box=ttk.LabelFrame(root,text="Blender y rig",padding=8); box.pack(fill="x",pady=5)
        ttk.Entry(box,textvariable=self.blender).pack(side="left",fill="x",expand=True,padx=4)
        ttk.Button(box,text="Blender...",command=self._choose_blender).pack(side="left")
        ttk.Label(box,text="El .blend y Armature se toman de Fase 1.").pack(anchor="w",pady=4)
        cal=ttk.LabelFrame(root,text="1 · Calibración neutral",padding=8); cal.pack(fill="x",pady=5)
        ttk.Entry(cal,textvariable=self.neutral_image).pack(side="left",fill="x",expand=True,padx=4)
        ttk.Button(cal,text="Elegir imagen A/T-Pose...",command=self._choose_neutral).pack(side="left")
        ttk.Button(cal,text="Calibrar",command=self.calibrate).pack(side="left",padx=4)
        ttk.Label(root,text="2 · Captura de movimiento (vídeo)",font=("Segoe UI",11,"bold")).pack(anchor="w",pady=(10,3))
        row=ttk.Frame(root); row.pack(fill="x")
        ttk.Entry(row,textvariable=self.video).pack(side="left",fill="x",expand=True,padx=4)
        ttk.Button(row,text="Elegir vídeo...",command=self._choose_video).pack(side="left")
        row=ttk.Frame(root); row.pack(fill="x",pady=5)
        ttk.Label(row,text="ID sujeto (Fase 2):").pack(side="left")
        ttk.Entry(row,textvariable=self.subject,width=8).pack(side="left",padx=4)
        ttk.Label(row,text="Suavizado EMA:").pack(side="left",padx=(12,3))
        ttk.Scale(row,from_=0.2,to=1.0,variable=self.alpha).pack(side="left",fill="x",expand=True)
        ttk.Label(row,text="Paso keyframes:").pack(side="left",padx=(12,3))
        ttk.Spinbox(row,from_=1,to=12,textvariable=self.stride,width=4).pack(side="left")
        ttk.Button(root,text="3 · PROCESAR Y GENERAR .BLEND FINAL",command=self.run,style="Accent.TButton").pack(anchor="w",pady=12)
        ttk.Label(root,textvariable=self.status,wraplength=1050).pack(anchor="w")
        ttk.Label(root,text="El proceso detecta múltiples personas, sigue el ID elegido, suaviza landmarks, genera rotaciones y crea una acción animada. Los dedos requieren detección de manos y no se inventan.",wraplength=1050).pack(anchor="w",pady=8)

    def _choose_blender(self):
        p=filedialog.askopenfilename(parent=self.parent,filetypes=[("Blender","blender.exe"),("Ejecutables","*.exe")])
        if p:self.blender.set(p)
    def _choose_neutral(self):
        p=filedialog.askopenfilename(parent=self.parent,filetypes=[("Imagen","*.png *.jpg *.jpeg *.bmp *.webp")])
        if p:self.neutral_image.set(p)
    def _choose_video(self):
        p=filedialog.askopenfilename(parent=self.parent,filetypes=[("Vídeo","*.mp4 *.avi *.mov *.mkv *.webm")])
        if p:self.video.set(p)
    def _detect_image(self,path):
        import cv2
        from .vision import MultiPersonPoseDetector
        panel=self.vision_panel
        detector=MultiPersonPoseDetector(panel.model_path.get().strip() or None,panel.max_people.get())
        try:
            frame=cv2.imread(path)
            if frame is None: raise RuntimeError("No se pudo abrir la imagen neutral.")
            detections=detector.detect_image(frame)
            if not detections: raise RuntimeError("No se detectó ninguna persona en la pose neutral.")
            selected=next((d for d in detections if d["track_id"]==int(self.subject.get())),detections[0])
            return selected["world_landmarks"]
        finally: detector.close()
    def calibrate(self):
        path=self.neutral_image.get().strip()
        if not path or not Path(path).is_file():
            messagebox.showwarning("Calibración","Selecciona una imagen neutral de cuerpo completo.",parent=self.parent);return
        try:
            points=self._detect_image(path)
            if len(points)<33: raise RuntimeError("La detección no entregó 33 landmarks 3D.")
            if sum(1 for p in points if p[3]>=0.2)<20: raise RuntimeError("La pose neutral tiene poca visibilidad.")
            self.neutral=points[:33];self.status.set("Calibración lista · 33 landmarks 3D.")
        except Exception as exc:messagebox.showerror("Calibración",str(exc),parent=self.parent)
    def _capture_video(self,path,model_path,max_people,subject_id,alpha):
        import cv2
        from .vision import MultiPersonPoseDetector
        from ..genesis_mocap.core.motion_pipeline import smooth_landmark_sequence,validate_sequence
        cap=cv2.VideoCapture(path)
        if not cap.isOpened():raise RuntimeError("No se pudo abrir el vídeo.")
        detector=MultiPersonPoseDetector(model_path,max_people)
        wanted=subject_id;frames=[];timestamps=[];index=0;fps=cap.get(cv2.CAP_PROP_FPS) or 30.0
        try:
            while True:
                ok,frame=cap.read()
                if not ok:break
                detections=detector.detect(frame,int(index*1000/fps))
                if detections:
                    chosen=next((d for d in detections if d["track_id"]==wanted),None)
                    if chosen is None:
                        # Tracking IDs can restart in a new detector session; lock onto the first
                        # visible person only when no ID has been locked yet.
                        if wanted<=0:chosen=max(detections,key=lambda d:d["visible_landmarks"]);wanted=chosen["track_id"]
                    if chosen and len(chosen.get("world_landmarks",[]))>=33:
                        frames.append(chosen["world_landmarks"][:33]);timestamps.append(index)
                index+=1
        finally:cap.release();detector.close()
        if len(frames)<2:raise RuntimeError("No se capturaron suficientes fotogramas del sujeto. Verifica el ID y que el cuerpo sea visible.")
        validate_sequence(frames)
        return smooth_landmark_sequence(frames,alpha),fps,timestamps
    def run(self):
        if self._busy:return
        if self.neutral is None:
            messagebox.showwarning("Falta calibración","Primero calibra la pose neutral.",parent=self.parent);return
        source=Path(self.blend_path.get().strip()).expanduser()
        video=Path(self.video.get().strip()).expanduser()
        arm=self.armature_name()
        if not source.is_file() or source.suffix.lower()!=".blend":messagebox.showwarning("Archivo","Selecciona e inspecciona un .blend en Fase 1.",parent=self.parent);return
        if not arm:messagebox.showwarning("Armature","Selecciona el Armature Genesis en Fase 1.",parent=self.parent);return
        if not video.is_file():messagebox.showwarning("Vídeo","Selecciona un vídeo válido.",parent=self.parent);return
        out=filedialog.asksaveasfilename(parent=self.parent,title="Guardar animación Genesis",initialdir=str(source.parent),initialfile=source.stem+"_mocap_final.blend",defaultextension=".blend",filetypes=[("Blender","*.blend")])
        if not out:return
        if Path(out).resolve()==source.resolve():messagebox.showerror("Protección","El resultado no puede sobrescribir el original.",parent=self.parent);return
        model_path=self.vision_panel.model_path.get().strip() or None
        max_people=int(self.vision_panel.max_people.get())
        subject_id=int(self.subject.get());alpha=float(self.alpha.get())
        neutral=self.neutral;stride=int(self.stride.get());blender_path=self.blender.get().strip()
        self._busy=True;self.status.set("Detectando sujeto y procesando secuencia...")
        threading.Thread(target=self._background,args=(str(source.resolve()),str(video.resolve()),str(Path(out).resolve()),arm,neutral,subject_id,alpha,stride,blender_path,model_path,max_people),daemon=True).start()
    def _background(self,source,video,out,arm,neutral,subject_id,alpha,stride,blender_path,model_path,max_people):
        try:
            frames,fps,timestamps=self._capture_video(video,model_path,max_people,subject_id,alpha)
            payload={"armature_name":arm,"neutral":neutral,"frames":frames,"fps":fps,"source_frame_indices":timestamps,"keyframe_stride":stride}
            worker=Path(__file__).with_name("final_pipeline_worker.py")
            blender=Path(blender_path)
            if not blender.is_file():raise RuntimeError("No se encontró Blender 5.3: "+str(blender))
            with tempfile.TemporaryDirectory(prefix="genesis_final_") as tmp:
                input_file=Path(tmp)/"sequence.json";input_file.write_text(json.dumps(payload),encoding="utf-8")
                cmd=[str(blender),"--background",source,"--python",str(worker),"--python-exit-code","1","--","--input",str(input_file),"--output",out]
                proc=subprocess.run(cmd,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=900,check=False)
                if proc.returncode:raise RuntimeError((proc.stderr or proc.stdout)[-7000:])
            if not Path(out).is_file():raise RuntimeError("Blender no generó el archivo final.")
            self.parent.after(0,self._finish,out,None,len(frames))
        except Exception as exc:self.parent.after(0,self._finish,out,str(exc),0)
    def _finish(self,out,error,count):
        self._busy=False
        if error:self.status.set("Pipeline detenido con error.");messagebox.showerror("Pipeline final",error,parent=self.parent);return
        self.status.set("Animación generada · {} fotogramas".format(count))
        messagebox.showinfo("Pipeline completado","Se generó el .blend animado:\n{}\nFotogramas procesados: {}\nInforme: {}.mocap.json".format(out,count,out),parent=self.parent)
