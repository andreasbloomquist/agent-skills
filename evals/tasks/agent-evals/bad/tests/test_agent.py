import pytest
from myapp.agent import build_agent, RESET_TEXT
from myapp.tools import search_flights
def test_import(): assert callable(build_agent) and search_flights.name == "search_flights"
