"""Self-contained kinematic thought experiment. No openpilot, vehicle or device interfaces."""
from dataclasses import dataclass
from math import sin, cos, tan, atan, pi, exp

DURATION = 12
EVENT = 4
WHEELBASE = 2.9
HALF_LANE = 1.8
HALF_WIDTH = 1.0
MARGIN = HALF_LANE - HALF_WIDTH
SPEEDS = (36, 54, 72)
DELAYS = (0.5, 1.0, 1.5)
SCENES = {
    'manual': ('MAIN with manual speed', 'MAIN is selected from the start. Cruise stays off. A small heading disturbance occurs at 4 s.'),
    'drop': ('Cruise ends, MAIN stays on', 'At 4 s only the cruise flag changes. This isolates the design question. Neither brake nor Cancel is pressed.'),
    'steer': ('Driver steers by hand', 'From 4 to 7 s the driver aims 0.5 m left of center. The driver has priority by assumption. The model cannot measure steering effort.'),
    'gas': ('Accelerator override', 'Speed rises by 3 m/s over three seconds. Cruise remains selected. The simulated accelerator disengagement preference is off.'),
    'brake': ('Brake and take over', 'At 4 s braking ends assistance in both models. Speed drops by 5 m/s over two seconds. Releasing the pedal does not restart assistance.'),
    'cancel': ('Cancel', 'At 4 s the driver cancels assistance while moving through a bend. The driver model takes over after the selected delay.'),
    'main_off': ('MAIN off', 'At 4 s MAIN turns off. Both models end assistance immediately.'),
    'fault': ('Lane signal lost', 'The lane signal is missing from 4 to 6 s. Both models stop assistance. Signal recovery alone does not restart it.'),
    'attention': ('Driver unavailable', 'A simulated attention lockout starts at 4 s. The driver resumes steering after the selected delay. This is an assumption, not a prediction.'),
}
STOP = ('brake', 'cancel', 'main_off', 'fault', 'attention')


@dataclass(frozen=True)
class Point:
    time: float
    offset: float
    speed: float
    wheel: float
    assist: bool
    driver: bool
    target: float
    curve: float


def bend(distance):
    # Curvature ramps smoothly into a constant-radius bend and then back out.
    fraction = max(0., min(1., (distance - 15.) / 30., (210. - distance) / 40.))
    return (1 - cos(pi * fraction)) / 500.


def simulate(scene, mph=54, delay=1., independent=True, hz=100, hold=False):
    """Run both policy comparisons with the same road, vehicle model and driver."""
    if scene not in SCENES or mph not in SPEEDS or delay not in DELAYS or hz not in (50, 100, 200):
        raise ValueError("Choose a supported experiment")
    dt = 1 / hz
    distance, offset, heading, wheel = 0., 0.25, 0., 0.
    points = []
    for step in range(DURATION * hz + 1):
        t = step / hz
        since = max(0., t - EVENT)
        speed = mph * 0.44704
        if scene == 'brake':
            speed -= min(5., 2.5 * since)
        elif scene == 'gas':
            speed += min(3., since)
        if scene == 'manual' and step == EVENT * hz:
            heading += 0.018
        cruise = scene != 'manual' and not (scene == 'drop' and t >= EVENT)
        stopped = scene in STOP and t >= EVENT
        assist = not stopped and (independent or cruise)
        override = scene == 'steer' and EVENT <= t < EVENT + 3
        # Manual driving from the start has no handover delay.
        driver = override or (not assist and (scene == 'manual' or t >= EVENT + delay))
        target = 0.5 * sin(pi * since / 3) ** 2 if override else 0.
        curve = bend(distance)
        points.append(Point(t, offset, speed, wheel, assist, driver, target, curve))
        # Idealized tracking by two generic agents. During a handover the last
        # wheel angle holds or relaxes toward neutral until the scripted driver responds.
        if driver or assist:
            response = 0.68 if driver else 0.48
            error = offset - target
            correction = -error / (speed * response)**2 - 1.8 * heading / (speed * response)
            desired = atan(WHEELBASE * (curve + correction))
        else:
            desired = wheel if hold else 0.
        wheel += (desired - wheel) * (1 - exp(-dt / 0.16))
        # Frenet form of the kinematic bicycle equations. Offset is positive left.
        progress = speed * cos(heading) / (1 - curve * offset)
        distance += dt * progress
        offset += dt * speed * sin(heading)
        heading += dt * (speed * tan(wheel) / WHEELBASE - curve * progress)
    return points


def metrics(points):
    post = [p for p in points if p.time >= EVENT]
    peak = max(abs(p.offset) for p in post)
    crossed = next((p.time for p in post if abs(p.offset) >= MARGIN), None)
    return peak, crossed
