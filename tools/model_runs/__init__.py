"""Measure the two models on the production request path and record their
streams: decision D1 (time from sending a request to the whole result, per
model, before the live proof) and build sheet row 7 (adapter tests against
recorded model outputs).

Not product code. It is run by the operator, in his own shell, with his key.
See `__main__.py` for how, and `guard.py` for what it may send.
"""
