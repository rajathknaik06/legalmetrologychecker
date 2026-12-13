from django import template

register = template.Library()
CLS = {"PASS": "success", "FAIL": "danger", "WARN": "warning", "REVIEW": "info", "NA": "secondary",
       "COMPLIANT": "success", "NON_COMPLIANT": "danger", "NEEDS_REVIEW": "warning"}
LABEL = {"PASS": "Pass", "FAIL": "Fail", "WARN": "Warning", "REVIEW": "Review", "NA": "N/A",
         "COMPLIANT": "Compliant", "NON_COMPLIANT": "Non-compliant", "NEEDS_REVIEW": "Needs review"}


@register.filter
def badge(status):
    return f'bg-{CLS.get(status, "secondary")}'


@register.filter
def status_label(status):
    return LABEL.get(status, status)


@register.filter
def dig(d, key):
    return d.get(key) if isinstance(d, dict) else None
