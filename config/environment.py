import os
from enum import Enum


class Environment(Enum):
    DEV = "dev"
    STAGING = "staging"
    PRODUCTION = "production"


ENV_CONFIG = {
    Environment.DEV: {
        "base_url": "https://practice.expandtesting.com/notes/app",
        "api_base_url": "https://practice.expandtesting.com/notes/api",
    },
    Environment.STAGING: {
        "base_url": "https://practice.expandtesting.com/notes/app",
        "api_base_url": "https://practice.expandtesting.com/notes/api",
    },
    Environment.PRODUCTION: {
        "base_url": "https://practice.expandtesting.com/notes/app",
        "api_base_url": "https://practice.expandtesting.com/notes/api",
    },
}


def get_environment():
    env_name = os.getenv("TEST_ENV", "dev").lower()
    try:
        return Environment(env_name)
    except ValueError:
        print(f"[WARNING] Unknown environment '{env_name}', defaulting to DEV")
        return Environment.DEV


def get_env_config():
    env = get_environment()
    return ENV_CONFIG[env]
