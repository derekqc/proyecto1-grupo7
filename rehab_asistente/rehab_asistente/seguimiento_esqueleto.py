#!/usr/bin/env python3
# simula la camara que sigue el esqueleto: angulo de rodilla con ruido y fatiga
import math
import random

import rclpy
from rclpy.node import Node

from rehab_interfaces.msg import EstadoArticular, EventoSesion
from rehab_asistente.qos_rehab import QOS_SENSOR, QOS_EVENTOS


class SeguimientoEsqueleto(Node):

    def __init__(self):
        super().__init__('seguimiento_esqueleto')

        self.declare_parameter('paciente_id', 'paciente_01')
        self.declare_parameter('articulacion', 'rodilla_derecha')
        self.declare_parameter('frecuencia_hz', 30.0)
        self.declare_parameter('angulo_paciente_max', 95.0)
        self.declare_parameter('ritmo_rep_hz', 0.25)
        self.declare_parameter('tasa_fatiga', 0.004)
        self.declare_parameter('ruido_vision_deg', 1.5)

        self.pub_estado = self.create_publisher(EstadoArticular, 'rehab/estado_articular', QOS_SENSOR)
        self.sub_eventos = self.create_subscription(EventoSesion, 'rehab/eventos', self.callback_evento, QOS_EVENTOS)

        self.en_sesion = False
        self.fatiga = 0.0
        self.fase = 0.0
        self.angulo_anterior = 0.0

        frecuencia = self.get_parameter('frecuencia_hz').value
        self.dt = 1.0 / frecuencia
        self.timer = self.create_timer(self.dt, self.callback_timer)
        self.get_logger().info('Seguimiento esqueletico listo, publicando a %.0f Hz' % frecuencia)

    def callback_evento(self, msg):
        if msg.tipo == 'INICIO':
            self.en_sesion = True
            self.fase = 0.0
            self.get_logger().info('Sesion iniciada, el paciente empieza a moverse')
        elif msg.tipo == 'FIN' or msg.tipo == 'CANCELADA':
            self.en_sesion = False
            self.get_logger().info('Sesion terminada, el paciente descansa')

    def callback_timer(self):
        # se leen en cada ciclo para que se puedan cambiar en caliente
        angulo_max = self.get_parameter('angulo_paciente_max').value
        ritmo = self.get_parameter('ritmo_rep_hz').value
        tasa_fatiga = self.get_parameter('tasa_fatiga').value
        ruido = self.get_parameter('ruido_vision_deg').value

        if self.en_sesion:
            self.fase = self.fase + 2.0 * math.pi * ritmo * self.dt
            # el paciente cansado ya no llega tan alto
            capacidad = angulo_max * (1.0 - 0.4 * self.fatiga)
            angulo = capacidad * 0.5 * (1.0 - math.cos(self.fase))
            self.fatiga = min(1.0, self.fatiga + tasa_fatiga * self.dt)
        else:
            angulo = 0.0
            self.fatiga = max(0.0, self.fatiga - 2.0 * tasa_fatiga * self.dt)

        velocidad = (angulo - self.angulo_anterior) / self.dt
        self.angulo_anterior = angulo

        msg = EstadoArticular()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.header.frame_id = 'camara_link'
        msg.paciente_id = self.get_parameter('paciente_id').value
        msg.articulacion = self.get_parameter('articulacion').value
        msg.angulo_deg = float(max(0.0, angulo + random.gauss(0.0, ruido)))
        msg.velocidad_deg_s = float(velocidad)
        msg.esfuerzo = float(min(1.0, self.fatiga + abs(random.gauss(0.0, 0.02))))
        self.pub_estado.publish(msg)


def main(args=None):
    rclpy.init(args=args)
    node = SeguimientoEsqueleto()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    node.destroy_node()
    rclpy.try_shutdown()


if __name__ == '__main__':
    main()
