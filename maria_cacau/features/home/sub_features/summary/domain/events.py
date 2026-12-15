"""Eventos relacionados ao resumo de produtos por período."""

from enum import Enum


class FeatureEvents(Enum):
    GENERATE_REPORT_ACTION = 'Generate report triggered'
    COPY_REPORT_ACTION     = 'Copy report triggered'
    SAVE_REPORT_ACTION     = 'Save report triggered'

    ERROR = 'ERROR  feature=summary'  # extra: code=
    QUERY = 'QUERY  feature=summary'
