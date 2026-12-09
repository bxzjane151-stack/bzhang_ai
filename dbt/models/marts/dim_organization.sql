select
    organization_id,
    organization_name,
    city,
    state
from {{ ref('stg_organizations') }}