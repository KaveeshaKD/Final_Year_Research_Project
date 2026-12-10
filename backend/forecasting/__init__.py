"""CeylonGo demand-forecasting engine.

Company-level monthly tourist demand forecasting and High/Medium/Low classification
(research component J26-ISE-312, H.M.V.L. Herath).

The package is framework-agnostic: it knows nothing about FastAPI or MongoDB, so the
same code runs from the API, the CLI and the tests.
"""

__version__ = "1.0.0"
