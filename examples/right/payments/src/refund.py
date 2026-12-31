"""Fictional teaching fixture. Amounts in whole cents."""
def valid_refund(charged, requested):
    return 0 < requested <= charged
