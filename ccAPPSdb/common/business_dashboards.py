"""One business dashboard shared by overview, production and scheduling workspaces."""
from copy import deepcopy

PREFERENCE_KEY='ccAPPSdb.common.cockpit'
DASHBOARD_ROWS=[
    {'rowname':'产品路径','cols':[{'width':12,'widgets':[('supplychaingraph',{})]}]},
    {'rowname':'指标','cols':[{'width':12,'widgets':[
        ('delivery_performance',{}),('manufacturing_orders',{}),('purchase_orders',{}),
        ('distribution_orders',{}),('inventory_by_location',{}),('material_alerts',{}),
        ('resource_utilization',{}),('capacity_alerts',{}),('resource_queue',{}),
    ]}]},
]


def dashboard_context(scope):
    # Older dashboard URLs continue to open the same unified business board.
    if scope not in (None,'','overview','supply','schedule'):
        raise ValueError('未知业务看板')
    return {
        'title':'业务看板','dashboard_scope':'overview',
        'dashboard_defaults':deepcopy(DASHBOARD_ROWS),
        'dashboard_preference_key':PREFERENCE_KEY+'.boards.unified',
    }


REMOVED_DASHBOARD_WIDGETS=frozenset({'execute','executegroup','quote','wizard','inbox','welcome','news'})


def available_dashboard_widgets(registry):
    """Only business indicators can be rendered or added through customization."""
    return {name:widget for name,widget in registry.items() if name not in REMOVED_DASHBOARD_WIDGETS}


def clean_dashboard_layout(layout):
    """Remove retired widgets and their empty groups without changing live widget options."""
    result=[]
    for row in layout:
        cols=[{**col,'widgets':[w for w in col.get('widgets',[]) if w and w[0] not in REMOVED_DASHBOARD_WIDGETS]}
              for col in row.get('cols',[])]
        if any(col['widgets'] for col in cols):
            result.append({**row,'cols':cols})
    return result
