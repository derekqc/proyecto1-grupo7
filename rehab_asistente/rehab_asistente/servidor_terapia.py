#!/usr/bin/env python3
# servidor de la rutina de terapia: accion, servicio de consulta y parametros
import time

import rclpy
from rclpy.node import Node
from rclpy.action import ActionServer, CancelResponse, GoalResponse
from rclpy.callback_groups import ReentrantCallbackGroup
from rclpy.executors import MultiThreadedExecutor
from rcl_interfaces.msg import SetParametersResult

from rehab_interfaces.msg import EstadoArticular, EventoSesion
from rehab_interfaces.srv import ConsultarPaciente
from rehab_interfaces.action import RutinaTerapia
from rehab_asistente.qos_rehab import QOS_SENSOR, QOS_EVENTOS


class ServidorTerapia(Node):

    def __init__(self):
        super().__init__('servidor_terapia')

        self.declare_parameter('nivel_resistencia', 5)
        self.declare_parameter('angulo_max_flexion', 90.0)
        self.declare_parameter('repeticiones', 15)
        self.declare_parameter('duracion_rutina_s', 900.0)
        self.declare_parameter('umbral_fatiga', 0.85)
        self.declare_parameter('tasa_control_hz', 10.0)

        self.config = {}
        for nombre in ['nivel_resistencia', 'angulo_max_flexion', 'repeticiones',
                       'duracion_rutina_s', 'umbral_fatiga', 'tasa_control_hz']:
            self.config[nombre] = self.get_parameter(nombre).value
        self.add_on_set_parameters_callback(self.callback_parametros)

        # reentrante + multihilo para que la accion no bloquee la suscripcion
        self.grupo = ReentrantCallbackGroup()

        self.sub_estado = self.create_subscription(
            EstadoArticular, 'rehab/estado_articular', self.callback_estado,
            QOS_SENSOR, callback_group=self.grupo)
        self.pub_eventos = self.create_publisher(EventoSesion, 'rehab/eventos', QOS_EVENTOS)
        self.srv_consulta = self.create_service(
            ConsultarPaciente, 'rehab/consultar_paciente', self.callback_consulta,
            callback_group=self.grupo)
        self.action_server = ActionServer(
            self, RutinaTerapia, 'rehab/rutina_terapia',
            execute_callback=self.execute_callback,
            goal_callback=self.goal_callback,
            cancel_callback=self.cancel_callback,
            callback_group=self.grupo)

        self.ultimo_estado = None
        self.sesion_activa = False
        self.paciente_actual = ''
        self.reiniciar_conteo()
        self.get_logger().info('Servidor de terapia listo')

    def reiniciar_conteo(self):
        self.reps = 0
        self.puntajes = []
        self.subiendo = False
        self.pico_actual = 0.0
        self.angulo_max_alcanzado = 0.0


    def callback_parametros(self, params):
        # si un valor esta fuera de rango no se cambia ninguno
        for p in params:
            if p.name == 'nivel_resistencia' and not (1 <= p.value <= 10):
                return SetParametersResult(successful=False, reason='nivel_resistencia va de 1 a 10')
            if p.name == 'angulo_max_flexion' and not (30.0 <= p.value <= 140.0):
                return SetParametersResult(successful=False, reason='angulo_max_flexion va de 30 a 140 grados')
            if p.name == 'repeticiones' and p.value < 1:
                return SetParametersResult(successful=False, reason='repeticiones debe ser mayor que 0')
            if p.name == 'umbral_fatiga' and not (0.1 <= p.value <= 1.0):
                return SetParametersResult(successful=False, reason='umbral_fatiga va de 0.1 a 1.0')
            if p.name == 'duracion_rutina_s' and p.value <= 0.0:
                return SetParametersResult(successful=False, reason='duracion_rutina_s debe ser positiva')
            if p.name == 'tasa_control_hz' and p.value <= 0.0:
                return SetParametersResult(successful=False, reason='tasa_control_hz debe ser positiva')

        for p in params:
            if p.name in self.config:
                self.config[p.name] = p.value
                self.get_logger().info('Parametro %s cambiado a %s' % (p.name, str(p.value)))
                if self.sesion_activa:
                    self.publicar_evento('AJUSTE', '%s = %s' % (p.name, str(p.value)))
        return SetParametersResult(successful=True)


    def publicar_evento(self, tipo, descripcion):
        msg = EventoSesion()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.paciente_id = self.paciente_actual
        msg.tipo = tipo
        msg.descripcion = descripcion
        msg.repeticion = self.reps
        msg.puntaje = float(self.puntaje_promedio())
        self.pub_eventos.publish(msg)
        self.get_logger().info('[%s] %s' % (tipo, descripcion))

    def callback_estado(self, msg):
        self.ultimo_estado = msg
        if self.sesion_activa:
            self.detectar_repeticion(msg.angulo_deg)

    def detectar_repeticion(self, angulo):
        angulo_max = self.config['angulo_max_flexion']
        if angulo > self.angulo_max_alcanzado:
            self.angulo_max_alcanzado = angulo

        # cuenta una repeticion cuando sube del 30% del angulo objetivo y baja de 15 grados
        if not self.subiendo and angulo > 0.3 * angulo_max:
            self.subiendo = True
            self.pico_actual = angulo
        elif self.subiendo:
            self.pico_actual = max(self.pico_actual, angulo)
            if angulo < 15.0:
                self.subiendo = False
                self.reps = self.reps + 1
                puntaje = self.calcular_puntaje(self.pico_actual)
                self.puntajes.append(puntaje)
                self.publicar_evento('REPETICION', 'Repeticion %d, pico %.1f grados, puntaje %.1f'
                                     % (self.reps, self.pico_actual, puntaje))
                if self.pico_actual > angulo_max + 5.0:
                    self.publicar_evento('SOBREFLEXION', 'El paciente paso el angulo maximo permitido')

    def calcular_puntaje(self, pico):
        # puntaje de 0 a 100 segun que tan cerca llego al angulo objetivo
        angulo_max = self.config['angulo_max_flexion']
        alcance = min(pico / angulo_max, 1.0)
        return 100.0 * alcance

    def puntaje_promedio(self):
        if len(self.puntajes) == 0:
            return 0.0
        return sum(self.puntajes) / len(self.puntajes)

    def esfuerzo_actual(self):
        if self.ultimo_estado is None:
            return 0.0
        return self.ultimo_estado.esfuerzo


    def callback_consulta(self, request, response):
        mismo_paciente = (request.paciente_id == self.paciente_actual)
        response.sesion_activa = self.sesion_activa and mismo_paciente
        if mismo_paciente:
            response.repeticiones_completadas = self.reps
            response.puntaje_promedio = float(self.puntaje_promedio())
            response.angulo_max_alcanzado = float(self.angulo_max_alcanzado)
            response.esfuerzo = float(self.esfuerzo_actual())
            response.mensaje = 'Datos de la ultima sesion de %s' % request.paciente_id
        else:
            response.mensaje = 'No hay sesiones registradas para %s' % request.paciente_id
        return response


    def goal_callback(self, goal_request):
        if self.sesion_activa:
            self.get_logger().warn('Ya hay una sesion en curso, se rechaza el goal')
            return GoalResponse.REJECT
        if goal_request.paciente_id == '':
            self.get_logger().warn('Goal sin paciente_id, se rechaza')
            return GoalResponse.REJECT
        return GoalResponse.ACCEPT

    def cancel_callback(self, goal_handle):
        self.get_logger().warn('El terapeuta pidio cancelar la sesion')
        return CancelResponse.ACCEPT

    def execute_callback(self, goal_handle):
        pedido = goal_handle.request
        self.paciente_actual = pedido.paciente_id
        self.reiniciar_conteo()
        self.sesion_activa = True
        self.publicar_evento('INICIO', 'Rutina %s para %s, %d repeticiones'
                             % (pedido.ejercicio, pedido.paciente_id, self.config['repeticiones']))

        inicio = time.time()
        aviso_fatiga = False
        feedback = RutinaTerapia.Feedback()
        resultado = RutinaTerapia.Result()
        motivo = 'rutina interrumpida'

        while rclpy.ok():
            if goal_handle.is_cancel_requested:
                self.sesion_activa = False
                goal_handle.canceled()
                self.publicar_evento('CANCELADA', 'Sesion cancelada por el terapeuta')
                resultado.completada = False
                resultado.repeticiones_realizadas = self.reps
                resultado.puntaje_final = float(self.puntaje_promedio())
                resultado.motivo = 'cancelada por el terapeuta'
                return resultado

            transcurrido = time.time() - inicio
            restante = max(0.0, self.config['duracion_rutina_s'] - transcurrido)
            esfuerzo = self.esfuerzo_actual()

            # avisa una vez cuando pasa el umbral
            if esfuerzo >= self.config['umbral_fatiga'] and not aviso_fatiga:
                aviso_fatiga = True
                self.publicar_evento('FATIGA', 'Esfuerzo del paciente en %.2f' % esfuerzo)
            if esfuerzo < self.config['umbral_fatiga'] - 0.1:
                aviso_fatiga = False

            feedback.repeticion_actual = self.reps
            feedback.puntaje = float(self.puntaje_promedio())
            feedback.angulo_actual = float(self.ultimo_estado.angulo_deg if self.ultimo_estado else 0.0)
            feedback.esfuerzo = float(esfuerzo)
            feedback.tiempo_restante_s = float(restante)
            goal_handle.publish_feedback(feedback)

            if self.reps >= self.config['repeticiones']:
                motivo = 'repeticiones completadas'
                break
            if restante <= 0.0:
                motivo = 'se cumplio el tiempo de la rutina'
                break
            time.sleep(1.0 / self.config['tasa_control_hz'])

        self.sesion_activa = False
        goal_handle.succeed()
        self.publicar_evento('FIN', 'Rutina terminada: %s' % motivo)
        resultado.completada = (self.reps >= self.config['repeticiones'])
        resultado.repeticiones_realizadas = self.reps
        resultado.puntaje_final = float(self.puntaje_promedio())
        resultado.motivo = motivo
        return resultado


def main(args=None):
    rclpy.init(args=args)
    node = ServidorTerapia()
    executor = MultiThreadedExecutor()
    executor.add_node(node)
    try:
        executor.spin()
    except KeyboardInterrupt:
        pass
    node.destroy_node()
    rclpy.try_shutdown()


if __name__ == '__main__':
    main()
