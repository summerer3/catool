"""Build the independent main.py files and exercise the very same control logic on the host."""
import random
import runpy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IDLE = (0, 0)


def advance(ctrl, ms, keys=0, target=False):
    for _ in range(ms//10):
        last = ctrl.tick(10, keys, target)
        assert max(map(abs, last)) <= 85
    return last


def exercise(number, controller):
    c = controller(number)
    if number != 7:
        assert advance(c, 1550, 1) == IDLE
    assert advance(c, 420) == IDLE
    if number in (1, 4):
        assert advance(c, 1300, 1) == IDLE
        assert advance(c, 600)[0] > 0
        assert c.mode == 0
        assert advance(c, 120, 1) == IDLE
        assert advance(c, 550)[0] > 0 and c.mode == 1
        if number == 1:
            advance(c, 50, 1)
            assert advance(c, 550) == (83, 0)
            assert advance(c, 120000) == IDLE and not c.on
        else:
            assert c.tick(10, sense=True) == IDLE
            assert max(advance(c, 600, target=True)) < 0
            a, b = advance(c, 900, target=True)
            assert a > 0 > b
            assert advance(c, 3000, target=True) == IDLE and c.fault
    if number in (2, 5):
        advance(c, 110, 1)
        assert advance(c, 600)[0] != 0
        if number == 2:
            for i in range(1, 48001):
                output = c.tick(100)
                if (c.time-c.start) % 2400000 >= 600000:
                    assert output == IDLE
                if 2401000 <= c.time-c.start < 2401100:
                    assert output != IDLE
            assert not c.on
        else:
            advance(c, 60, 1)
            assert not c.on and advance(c, 300) == IDLE
    if number == 3:
        assert advance(c, 300, 1)[0] > 0
        assert c.tick(10, 0) == IDLE
        assert advance(c, 400, 2) == IDLE
        advance(c, 420)
        assert advance(c, 200, 2)[0] < 0
        assert advance(c, 900, 2) == IDLE
        assert advance(c, 300, 3) == IDLE
    if number == 6:
        assert advance(c, 600, 1)[0] != 0
        for _ in range(12000):
            c.tick(100, 1)
        assert not c.on
        advance(c, 500)
        assert advance(c, 500, 2) == IDLE
        assert advance(c, 600, 2, True)[0] != 0
        assert c.tick(10, 0) == IDLE
    if number == 7:
        assert advance(c, 28900, target=True) == IDLE
        assert advance(c, 1500, target=True) == IDLE
        advance(c, 150)
        assert advance(c, 700, target=True)[0] != 0
        assert advance(c, 300000) == IDLE
    assert c.tick(10, fault=True) == IDLE
    assert advance(c, 1600, 1) == IDLE and c.fault
    c = controller(number)
    assert c.tick(390) == IDLE and c.fault


if __name__ == '__main__':
    random.seed(73)
    template = (ROOT/'source/controller.py').read_text()
    for i in range(1, 8):
        folder, = ROOT.glob('%02d_*' % i)
        path = folder/'main.py'
        path.write_text(template.replace('KIT = 0', 'KIT = '+str(i)))
        program = runpy.run_path(str(path))
        exercise(program['KIT'], program['Control'])
        print(folder.name, 'logic OK')
