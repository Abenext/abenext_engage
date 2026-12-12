app_name = "abenext_engage"
app_title = "Abenext Engage"
app_publisher = "Abenext"
app_description = "Intelligent voice and chat agents - internal E1 proof"
app_license = "Internal development only; final license terms pending owner decision"
app_email = "hello@abenext.com"

# Simulation only; the gate returns without work on mixed or non-enabled sites.
scheduler_events = {"cron": {"* * * * *": ["abenext_engage.execution_scheduler.tick"], "0 */6 * * *": ["abenext_engage.engage_license_api.refresh_v2"]}}

# Initialize missing site encryption only during authorized installation.
before_install = "abenext_engage.install_setup.before_install"
