# Proyecto 7: asistente robótico para terapias de rehabilitación motriz

Proyecto 1 de Simulación de Sistemas Robóticos, grupo 7. ROS 2 Jazzy en Ubuntu 24.04.

El sistema simula un asistente para terapias de rodilla en hospitales del IESS y del MSP. Una cámara
(simulada) sigue el esqueleto del paciente y publica el ángulo de la articulación. Un nodo central va a
manejar la rutina de 15 minutos como una acción con el puntaje como feedback y con opción de cancelar si el
paciente se fatiga.

## Paquetes

- `rehab_interfaces` (ament_cmake): mensajes `EstadoArticular` y `EventoSesion`, servicio
  `ConsultarPaciente` y acción `RutinaTerapia`.
- `rehab_asistente` (ament_python): nodos. Por ahora está `seguimiento_esqueleto`, que publica
  `/rehab/estado_articular` a 30 Hz con QoS Best Effort.

## Cómo compilar

```bash
mkdir -p ~/ws_rehab/src
cd ~/ws_rehab/src
git clone https://github.com/derekqc/ssr-proyecto7-rehabilitacion.git .
cd ~/ws_rehab
colcon build
source install/setup.bash
```

## Cómo probar

```bash
ros2 interface show rehab_interfaces/action/RutinaTerapia
ros2 run rehab_asistente seguimiento_esqueleto
ros2 topic echo /rehab/estado_articular
```

## Avance

- [x] Resumen de la problemática
- [x] Diseño de nodos, tópicos y QoS
- [x] Interfaces (msg, srv, action)
- [x] Nodo de seguimiento esquelético simulado
- [ ] Servidor de la acción (conteo de repeticiones y puntaje)
- [ ] Parámetros dinámicos con validación
- [ ] Servicio de consulta del paciente
- [ ] Nodo de interfaz del terapeuta y cancelación por fatiga
- [ ] Launch con YAML
- [ ] Pruebas e informe
