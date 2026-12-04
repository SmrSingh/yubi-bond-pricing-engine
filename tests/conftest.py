from hypothesis import settings

# Same generated examples on every run, so an unattended build is repeatable.
settings.register_profile("repeatable", derandomize=True)
settings.load_profile("repeatable")
