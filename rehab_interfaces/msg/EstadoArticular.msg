# Estado de una articulacion del paciente medido por el nodo de vision
std_msgs/Header header
string paciente_id
string articulacion
float32 angulo_deg
float32 velocidad_deg_s
# esfuerzo estimado del paciente, de 0.0 (descansado) a 1.0 (agotado)
float32 esfuerzo
