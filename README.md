# Proyecto 7: asistente robótico para terapias de rehabilitación motriz

Proyecto 1 de Simulación de Sistemas Robóticos, grupo 7 (Peter Miranda, Diego Pontón, Derek Quinde). ROS 2 Jazzy en Ubuntu 24.04.

El sistema simula un asistente para terapias de rodilla en hospitales del IESS y del MSP. Una cámara
(simulada) sigue el esqueleto del paciente y publica el ángulo de la articulación. Un nodo central maneja la
rutina de 15 minutos como una acción: cuenta repeticiones, calcula un puntaje, lo envía como feedback y avisa
cuando el paciente llega a fatiga extrema para que el terapeuta pueda cancelar.

## Paquetes

- `rehab_interfaces` (ament_cmake): mensajes `EstadoArticular` y `EventoSesion`, servicio
  `ConsultarPaciente` y acción `RutinaTerapia`.
- `rehab_asistente` (ament_python): nodos `seguimiento_esqueleto`, `servidor_terapia`,
  `interfaz_terapeuta` y `consultar_paciente`.
- `rehab_bringup`: `launch/rehab.launch.xml` y `config/terapia.yaml`.

## Tópicos y QoS

| Tópico | Mensaje | QoS |
|---|---|---|
| `/rehab/estado_articular` | `EstadoArticular` | Best Effort, depth 5 (30 Hz) |
| `/rehab/eventos` | `EventoSesion` | Reliable + Transient Local, depth 20 |

Acción: `/rehab/rutina_terapia`. Servicio: `/rehab/consultar_paciente`.

## Parámetros de `servidor_terapia`

| Parámetro | Inicial | Rango |
|---|---|---|
| `nivel_resistencia` | 5 | 1 a 10 |
| `angulo_max_flexion` | 90.0 | 30 a 140 |
| `repeticiones` | 15 | mayor que 0 |
| `duracion_rutina_s` | 900.0 | mayor que 0 |
| `umbral_fatiga` | 0.85 | 0.1 a 1.0 |

Se pueden cambiar durante la rutina con `ros2 param set`. Si el valor está fuera de rango, el nodo lo rechaza.

## Dependencias

- Ubuntu 24.04 con ROS 2 Jazzy (`ros-jazzy-desktop`), que ya trae `rclpy`, `std_msgs`, `action_msgs`,
  `rcl_interfaces`, `rosidl_default_generators`, `launch_ros` y `rqt_graph`.
- colcon: `sudo apt install python3-colcon-common-extensions`
- Python 3.12 (viene con Ubuntu 24.04). No se usan librerías de Python externas.

Si falta algo, se puede instalar con rosdep desde la raíz del workspace:

```bash
sudo rosdep init   # solo la primera vez
rosdep update
rosdep install --from-paths src --ignore-src -y
```

## Cómo compilar

```bash
mkdir -p ~/ws_rehab/src
cd ~/ws_rehab/src
git clone https://github.com/derekqc/proyecto1-grupo7.git .
cd ~/ws_rehab
colcon build
source install/setup.bash
```

## Cómo correr

```bash
ros2 launch rehab_bringup rehab.launch.xml
```

A los 3 segundos la interfaz manda la rutina y empieza a mostrar el feedback.

## Pruebas

```bash
ros2 topic info /rehab/eventos -v
ros2 param set /servidor_terapia repeticiones 20
ros2 param set /servidor_terapia nivel_resistencia 15
ros2 run rehab_asistente consultar_paciente
ros2 param set /seguimiento_esqueleto tasa_fatiga 0.03
rqt_graph
```

El cambio de `tasa_fatiga` hace que el paciente simulado se canse más rápido. Cuando el esfuerzo pasa de 0.85
la interfaz cancela la rutina.
