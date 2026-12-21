from . import controllers
from . import models
from . import wizard


def post_init_hook(env):
    env["innotexia.sign.source"]._install_defaults()
