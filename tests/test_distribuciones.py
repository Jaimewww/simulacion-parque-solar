"""Shared numerical contract accepted in Issue #2 comment 7365686805.

Synthetic integer-shape Beta polynomials provide independent exact oracles.
The verification tolerance is absolute 1e-9, dimensionless for this module.
"""

import ast
from decimal import Decimal, localcontext
from fractions import Fraction
import inspect
import math
from pathlib import Path
import random
import unittest

from solar_sim import deterministico
import solar_sim.distribuciones as distributions


TOLERANCE = 1e-9
# Gamma(a+b)/(Gamma(a)*Gamma(b)) for integer shapes, from factorials.
INTEGER_CASES = ((2, 2, 6), (4, 2, 20), (2, 4, 20), (3, 3, 30), (3, 4, 60))


class DistributionTests(unittest.TestCase):
    def assert_close(self, actual, expected):
        self.assertAlmostEqual(actual, float(expected), delta=TOLERANCE)

    def test_canonical_signatures(self):
        for name, arguments in {
            "standard_normal_pdf": ("z",), "standard_normal_cdf": ("z",),
            "beta_mean": ("alpha", "beta"), "beta_pdf": ("x", "alpha", "beta"),
        }.items():
            function = getattr(distributions, name)
            self.assertEqual(tuple(inspect.signature(function).parameters), arguments)
            self.assertTrue(inspect.getdoc(function))

    def test_existing_deterministic_imports_are_preserved(self):
        for name in ("standard_normal_pdf", "standard_normal_cdf", "beta_mean"):
            self.assertIs(getattr(deterministico, name), getattr(distributions, name))

    def test_normal_density_at_origin(self):
        self.assert_close(distributions.standard_normal_pdf(0), 1/math.sqrt(2*math.pi))

    def test_normal_cdf_limits(self):
        self.assertEqual(distributions.standard_normal_cdf(0), .5)
        self.assertEqual(distributions.standard_normal_cdf(-math.inf), 0)
        self.assertEqual(distributions.standard_normal_cdf(math.inf), 1)
        self.assertEqual(distributions.standard_normal_pdf(-math.inf), 0)
        self.assertEqual(distributions.standard_normal_pdf(math.inf), 0)

    def test_normal_symmetries(self):
        for z in (0., .1, 1., 2., 8., 40.):
            self.assertEqual(distributions.standard_normal_pdf(z), distributions.standard_normal_pdf(-z))
            self.assert_close(distributions.standard_normal_cdf(z)+distributions.standard_normal_cdf(-z), 1)

    def test_normal_cdf_is_monotone(self):
        values=[distributions.standard_normal_cdf(z) for z in (-40,-8,-2,-1,0,1,2,8,40)]
        self.assertEqual(values, sorted(values))
        self.assertTrue(all(0 <= value <= 1 for value in values))

    def test_negative_normal_tail_is_not_erased(self):
        self.assertGreater(distributions.standard_normal_cdf(-8), 0)
        self.assertLess(distributions.standard_normal_cdf(-8), 1e-14)
        self.assertEqual(distributions.standard_normal_pdf(1e308), 0)

    def test_invalid_normal_arguments(self):
        for function in (distributions.standard_normal_pdf, distributions.standard_normal_cdf):
            for value in (math.nan, True, None, "0"):
                with self.subTest(function=function.__name__, value=value), self.assertRaises(ValueError):
                    function(value)

    def test_beta_density_matches_exact_polynomials(self):
        for alpha, beta, coefficient in INTEGER_CASES:
            for x in (Fraction(1,100),Fraction(1,4),Fraction(1,2),Fraction(9,10),Fraction(99,100)):
                expected=coefficient*x**(alpha-1)*(1-x)**(beta-1)
                with self.subTest(alpha=alpha, beta=beta, x=x):
                    self.assert_close(distributions.beta_pdf(float(x),alpha,beta), expected)

    def test_beta_density_zero_outside_open_support(self):
        for x in (-100., -1., -0., 0., 1., 2., 100.):
            self.assertEqual(distributions.beta_pdf(x,2,2), 0)

    def test_beta_density_reflection(self):
        for x in (.125,.25,.5,.75,.875):
            self.assert_close(distributions.beta_pdf(x,4,2), distributions.beta_pdf(1-x,2,4))

    def test_beta_density_normalization_and_first_moment(self):
        panels=4096
        for alpha,beta,_ in INTEGER_CASES:
            mass, moment = [], []
            for i in range(panels+1):
                x=i/panels
                weight=1 if i in (0,panels) else (4 if i%2 else 2)
                density=distributions.beta_pdf(x,alpha,beta)
                mass.append(weight*density)
                moment.append(weight*x*density)
            self.assert_close(math.fsum(mass)/(3*panels), 1)
            self.assert_close(math.fsum(moment)/math.fsum(mass), Fraction(alpha,alpha+beta))

    def test_beta_density_large_shapes_against_integer_normalization(self):
        with localcontext() as context:
            context.prec=65
            expected=Decimal(1999)*Decimal(math.comb(1998,999))/(Decimal(2)**1998)
        self.assert_close(distributions.beta_pdf(.5,1000,1000), expected)

    def test_beta_density_boundary_roundoff_and_underflow(self):
        for x in (math.nextafter(0.,1.), math.nextafter(1.,0.), 1e-300):
            value=distributions.beta_pdf(x,4,2)
            self.assertTrue(math.isfinite(value))
            self.assertGreaterEqual(value, 0)
        self.assertEqual(distributions.beta_pdf(1e-300,4,2), 0)

    def test_beta_density_validates_shapes_even_outside_support(self):
        for bad in (0,1,-1,math.inf,-math.inf,math.nan,True,None,"2"):
            for x in (0.,.5,1.):
                for alpha,beta in ((bad,2),(2,bad)):
                    with self.subTest(x=x,alpha=alpha,beta=beta), self.assertRaises(ValueError):
                        distributions.beta_pdf(x,alpha,beta)

    def test_beta_density_rejects_invalid_x(self):
        for value in (math.inf,-math.inf,math.nan,True,None,"0.5"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                distributions.beta_pdf(value,2,2)

    def test_beta_density_reports_unrepresentable_normalization(self):
        for shape in (1e100,1e308):
            with self.subTest(shape=shape), self.assertRaisesRegex(ValueError, "precision|finite|represent"):
                distributions.beta_pdf(.5,shape,shape)

    def test_beta_mean_exact_values_and_large_shapes(self):
        for alpha,beta,_ in INTEGER_CASES:
            self.assert_close(distributions.beta_mean(alpha,beta), Fraction(alpha,alpha+beta))
        self.assertEqual(distributions.beta_mean(1e308,1e308), .5)

    def test_beta_mean_invalid_shapes(self):
        for bad in (0,1,-1,math.inf,math.nan,True,None,"2"):
            for alpha,beta in ((bad,2),(2,bad)):
                with self.subTest(alpha=alpha,beta=beta), self.assertRaises(ValueError):
                    distributions.beta_mean(alpha,beta)

    def test_neutral_module_dependencies(self):
        tree=ast.parse(Path(distributions.__file__).read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node,ast.Import):
                self.assertTrue(all(alias.name in {"math","numbers"} for alias in node.names))
            elif isinstance(node,ast.ImportFrom):
                self.assertIn(node.module, {"math","numbers"})

    def test_no_random_consumption(self):
        state=random.getstate()
        for _ in range(3):
            distributions.standard_normal_pdf(1)
            distributions.standard_normal_cdf(-1)
            distributions.beta_mean(4,2)
            distributions.beta_pdf(.25,4,2)
        self.assertEqual(random.getstate(),state)


if __name__ == "__main__":
    unittest.main()
