"""Legal notice (Impressum) data, read from the environment at build time.

The values are deliberately not part of the code or the data: they come from environment
variables, so a CI/CD variable (today) or a container environment (later) can supply them
without any code change.
"""

from __future__ import annotations

import os
import re
from collections.abc import Mapping
from dataclasses import dataclass

ENV_NAME = "PYTASTING_IMPRINT_NAME"
ENV_ADDRESS = "PYTASTING_IMPRINT_ADDRESS"
ENV_EMAIL = "PYTASTING_IMPRINT_EMAIL"
ENV_PHONE = "PYTASTING_IMPRINT_PHONE"

REQUIRED_ENV = (ENV_NAME, ENV_ADDRESS, ENV_EMAIL)


@dataclass(frozen=True)
class Imprint:
    name: str = ""
    address_lines: tuple[str, ...] = ()
    email: str = ""
    phone: str = ""

    @classmethod
    def from_env(cls, environ: Mapping[str, str] | None = None) -> Imprint:
        env = os.environ if environ is None else environ
        # A literal "\n" is accepted as line break, because single-line variable
        # editors (CI settings, `docker run -e`) cannot easily hold real line breaks.
        address = re.split(r"\r?\n|\\n", env.get(ENV_ADDRESS, ""))
        return cls(
            name=env.get(ENV_NAME, "").strip(),
            address_lines=tuple(line.strip() for line in address if line.strip()),
            email=env.get(ENV_EMAIL, "").strip(),
            phone=env.get(ENV_PHONE, "").strip(),
        )

    def missing(self) -> list[str]:
        """Names of the required environment variables that are not set."""
        values = {ENV_NAME: self.name, ENV_ADDRESS: self.address_lines, ENV_EMAIL: self.email}
        return [name for name in REQUIRED_ENV if not values[name]]
