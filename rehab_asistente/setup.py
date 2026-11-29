from setuptools import setup

package_name = 'rehab_asistente'

setup(
    name=package_name,
    version='0.1.0',
    packages=[package_name],
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='derek',
    maintainer_email='derek@todo.todo',
    description='Asistente robotico para terapias de rehabilitacion motriz',
    license='TODO: License declaration',
    entry_points={
        'console_scripts': [
            'seguimiento_esqueleto = rehab_asistente.seguimiento_esqueleto:main',
            'servidor_terapia = rehab_asistente.servidor_terapia:main',
            'interfaz_terapeuta = rehab_asistente.interfaz_terapeuta:main',
            'consultar_paciente = rehab_asistente.consultar_paciente:main',
        ],
    },
)
