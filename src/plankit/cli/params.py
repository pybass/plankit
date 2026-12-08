from typing import Annotated

from cyclopts import Parameter

from plankit.core.core import Core

type InjectedCore = Annotated[Core, Parameter(parse=False)]  # a Core injected by the launcher, invisible to CLI parsing
