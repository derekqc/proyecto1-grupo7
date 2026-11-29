#!/usr/bin/env python3
# cliente del servicio de consulta
# uso: ros2 run rehab_asistente consultar_paciente --ros-args -p paciente_id:=paciente_01
import rclpy
from rclpy.node import Node

from rehab_interfaces.srv import ConsultarPaciente


class ConsultaPaciente(Node):

    def __init__(self):
        super().__init__('consultar_paciente')
        self.declare_parameter('paciente_id', 'paciente_01')
        self.cliente = self.create_client(ConsultarPaciente, 'rehab/consultar_paciente')
        while not self.cliente.wait_for_service(timeout_sec=1.0):
            self.get_logger().info('Esperando el servicio rehab/consultar_paciente...')

    def consultar(self):
        request = ConsultarPaciente.Request()
        request.paciente_id = self.get_parameter('paciente_id').value
        futuro = self.cliente.call_async(request)
        rclpy.spin_until_future_complete(self, futuro)
        return futuro.result()


def main(args=None):
    rclpy.init(args=args)
    node = ConsultaPaciente()
    r = node.consultar()
    node.get_logger().info(r.mensaje)
    node.get_logger().info('Sesion activa: %s | repeticiones: %d | puntaje: %.1f | angulo max: %.1f | esfuerzo: %.2f'
                           % (r.sesion_activa, r.repeticiones_completadas, r.puntaje_promedio,
                              r.angulo_max_alcanzado, r.esfuerzo))
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
