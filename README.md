# Genesis Mocap — Tester integral

## Ejecución local (Windows)
```powershell
$env:BLENDER_EXECUTABLE = "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
$env:PYTHONPATH = "app"
python -m genesis_mocap_tester
```

## Prueba combinada Fases 3, 4 y 5
1. En Fase 1 selecciona el archivo .blend y el Armature Genesis.
2. En Fase 2 conserva la detección multipersona y selecciona el sujeto objetivo para identificar su ID.
3. En Fases 3-4-5 carga una imagen de calibración A-Pose/T-Pose y pulsa Calibrar.
4. Selecciona el vídeo de movimiento. Usa el ID de sujeto de Fase 2; el valor 0 selecciona automáticamente la primera persona válida.
5. Ajusta el suavizado EMA y el paso de keyframes y pulsa PROCESAR Y GENERAR .BLEND FINAL.
6. Blender se ejecuta en background y genera una copia animada y un informe .mocap.json. El archivo original no se sobrescribe.

## Integración
- Fase 3: landmarks 3D de MediaPipe Pose, calibración neutral y rotaciones de segmentos corporales en el rig.
- Fase 4: estabilización temporal EMA y tolerancia a oclusiones breves.
- Fase 5: acción animada, keyframes de rotación, interpolación Bezier y muestreo configurable para reducir claves.

El modelo Pose Landmarker proporciona 33 puntos corporales, no puntos detallados de dedos. Los dedos no se animan en esta entrega. Los huesos no encontrados y los segmentos no calculables se registran en el informe. La prueba real requiere el .blend Genesis y un vídeo donde el sujeto permanezca visible.
