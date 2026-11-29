#!/usr/bin/env python3
# interfaz del terapeuta: manda la rutina, muestra el feedback y cancela si hay fatiga
import rclpy
from rclpy.node import Node
from rclpy.action import ActionClient
from action_msgs.msg import GoalStatus

from rehab_interfaces.msg import EventoSesion
from rehab_interfaces.action import RutinaTerapia
from rehab_asistente.qos_rehab import QOS_EVENTOS


class InterfazTerapeuta(Node):

    def __init__(self):
        super().__init__('interfaz_terapeuta')

        self.declare_parameter('paciente_id', 'paciente_01')
        self.declare_parameter('ejercicio', 'flexion_rodilla')
        self.declare_parameter('cancelar_por_fatiga', True)
        self.declare_parameter('espera_inicio_s', 3.0)

        self.cliente = ActionClient(self, RutinaTerapia, 'rehab/rutina_terapia')
        self.sub_eventos = self.create_subscription(EventoSesion, 'rehab/eventos', self.callback_evento, QOS_EVENTOS)

        self.goal_handle = None
        self.contador_feedback = 0
        espera = self.get_parameter('espera_inicio_s').value
        self.timer_inicio = self.create_timer(espera, self.enviar_goal)
        self.get_logger().info('Interfaz del terapeuta lista, la rutina arranca en %.1f s' % espera)

    def enviar_goal(self):
        self.timer_inicio.cancel()
        if not self.cliente.wait_for_server(timeout_sec=5.0):
            self.get_logger().error('No se encontro el servidor de terapia')
            return
        goal = RutinaTerapia.Goal()
        goal.paciente_id = self.get_parameter('paciente_id').value
        goal.ejercicio = self.get_parameter('ejercicio').value
        self.get_logger().info('Enviando rutina %s para %s' % (goal.ejercicio, goal.paciente_id))
        futuro = self.cliente.send_goal_async(goal, feedback_callback=self.callback_feedback)
        futuro.add_done_callback(self.callback_respuesta_goal)

    def callback_respuesta_goal(self, futuro):
        goal_handle = futuro.result()
        if not goal_handle.accepted:
            self.get_logger().warn('El servidor rechazo la rutina')
            return
        self.goal_handle = goal_handle
        self.get_logger().info('Rutina aceptada')
        goal_handle.get_result_async().add_done_callback(self.callback_resultado)

    def callback_feedback(self, msg):
        fb = msg.feedback
        # solo imprimo 1 de cada 10 feedback
        self.contador_feedback = self.contador_feedback + 1
        if self.contador_feedback % 10 == 0:
            self.get_logger().info('Rep %d | puntaje %.1f | angulo %.1f | esfuerzo %.2f | quedan %.0f s'
                                   % (fb.repeticion_actual, fb.puntaje, fb.angulo_actual,
                                      fb.esfuerzo, fb.tiempo_restante_s))

    def callback_resultado(self, futuro):
        respuesta = futuro.result()
        r = respuesta.result
        if respuesta.status == GoalStatus.STATUS_CANCELED:
            estado = 'CANCELADA'
        elif respuesta.status == GoalStatus.STATUS_SUCCEEDED:
            estado = 'TERMINADA'
        else:
            estado = 'ABORTADA'
        self.get_logger().info('Rutina %s: %d repeticiones, puntaje final %.1f (%s)'
                               % (estado, r.repeticiones_realizadas, r.puntaje_final, r.motivo))
        self.goal_handle = None

    def callback_evento(self, msg):
        if msg.tipo != 'REPETICION':
            self.get_logger().info('Evento %s: %s' % (msg.tipo, msg.descripcion))
        if msg.tipo == 'FATIGA' and self.goal_handle is not None:
            if self.get_parameter('cancelar_por_fatiga').value:
                self.get_logger().warn('Fatiga extrema, el terapeuta cancela la sesion')
                self.goal_handle.cancel_goal_async()


def main(args=None):
    rclpy.init(args=args)
    node = InterfazTerapeuta()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    node.destroy_node()
    rclpy.try_shutdown()


if __name__ == '__main__':
    main()
