"""Checks the PPS request that sm5440_direct.c makes, with the driver's code."""
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

SOURCE = Path(__file__).resolve().parents[1] / 'kernel/drivers/sm5440_direct.c'
FUNCTIONS = ('sm5440_pps_op_curr', 'sm5440_floor_ma', 'sm5440_request_ma',
             'sm5440_fit_request', 'sm5440_target_mv')

HEADER = r'''
#include <assert.h>
#include <errno.h>
#include <stdio.h>
#define min(a, b) ((a) < (b) ? (a) : (b))
#define max(a, b) ((a) > (b) ? (a) : (b))
#define clamp(v, lo, hi) min(max(v, lo), hi)
#define clamp_t(t, v, lo, hi) clamp((t)(v), (t)(lo), (t)(hi))
#define rounddown(x, y) ((x) - (x) % (y))
#define DIV_ROUND_UP(n, d) (((n) + (d) - 1) / (d))
'''

MAIN = r'''
static int fit(int pack_mv, int max_mv, int max_ma, int *mv, int *ma)
{
    int floor_mv = sm5440_target_mv(pack_mv * 1000);

    *mv = floor_mv;
    return sm5440_fit_request(max_mv, max_ma, floor_mv, mv, ma);
}

int main(void)
{
    int mv, ma, pack, source, knob;

    /* A 3 A source: its limit wins over the 3400 mA default. */
    assert(!fit(3900, 11000, 3000, &mv, &ma) && mv == 8900 && ma == 3000);
    /* A 5 A source: the request stays at the default. */
    assert(!fit(3900, 11000, 5000, &mv, &ma) && mv == 8900 && ma == 3400);
    /* A source that cannot carry 15 W at the lowest bus voltage. */
    assert(fit(3900, 11000, 1800, &mv, &ma) == -ERANGE);
    assert(!fit(3900, 11000, 1850, &mv, &ma) && ma == 1850);
    /* A profile that ends below what this pack needs. */
    assert(fit(4300, 9000, 3000, &mv, &ma) == -ERANGE);
    /* The loop may aim higher than the profile: the profile wins. */
    mv = 10000;
    assert(!sm5440_fit_request(9500, 3000, 9000, &mv, &ma) && mv == 9500);

    /* Never above the source, never off step, never below TCPM's 15 W. */
    for (knob = 1000; knob <= 5000; knob += 25)
        for (source = 1000; source <= 5000; source += 50)
            for (pack = 3500; pack <= 4400; pack += 7) {
                pps_op_curr_ma = knob;
                if (fit(pack, 11000, source, &mv, &ma))
                    continue;
                assert(ma <= source && ma % 50 == 0);
                assert(mv <= 11000 && mv % 20 == 0);
                assert(mv >= sm5440_target_mv(pack * 1000));
                assert(ma * mv / 1000 >= 15000);
            }
    return 0;
}
'''


class RequestTests(unittest.TestCase):
    def test_request_fits_the_source(self):
        text = SOURCE.read_text()
        code = HEADER
        code += '\n'.join(re.findall(r'^#define SM5440_\w+\s+\d+$', text, re.M))
        code += '\nstatic unsigned int pps_op_curr_ma = SM5440_PPS_OP_CURR_DEFAULT_MA;\n'
        for name in FUNCTIONS:
            match = re.search(r'^static int ' + name + r'\([^;]+?\n\{.*?\n\}', text, re.S | re.M)
            self.assertTrue(match, 'Missing tested function: ' + name)
            code += match[0] + '\n'
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / 'request.c'
            source.write_text(code + MAIN)
            binary = Path(tmp) / 'request'
            subprocess.run(['cc', '-Wall', '-Wextra', '-Werror', str(source), '-o', str(binary)], check=True)
            subprocess.run([str(binary)], check=True)

    def test_every_request_is_fitted(self):
        # One place sends the current, and it fits the request just before.
        text = SOURCE.read_text()
        self.assertEqual(text.count('POWER_SUPPLY_PROP_CURRENT_NOW'), 1)
        self.assertRegex(text, r'(?s)ret = sm5440_fit_request\([^;]+;\s+if \(ret\)\s+return ret;'
                               r'\s+ret = sm5440_psy_set\(sm->tcpm, POWER_SUPPLY_PROP_CURRENT_NOW')


if __name__ == '__main__':
    unittest.main()
