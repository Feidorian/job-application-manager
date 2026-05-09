"""Config routes"""

from fastapi import APIRouter, HTTPException

from backend.services.config_service import ConfigService

from backend.schemas import ConfigResponse, ConfigUpdateRequest, ConfigListResponse

router = APIRouter()


@router.get("", response_model=ConfigListResponse)
def list_config():
    """Get all configuration values"""
    service = ConfigService()
    config = service.get_all()

    # Include defaults for keys not set
    all_config = {}
    for key in service.DEFAULTS:
        all_config[key] = config.get(key) or service.DEFAULTS.get(key)

    # Add any user-set keys not in defaults
    for key, value in config.items():
        all_config[key] = value

    # Ensure all values are strings (some may be stored as other types)
    all_config = {k: str(v) if v is not None else None for k, v in all_config.items()}

    return ConfigListResponse(config=all_config)


@router.post("/reset", status_code=204)
def reset_config():
    """Reset all configuration to defaults"""
    service = ConfigService()
    service.reset()


# Generic key routes
@router.get("/{key}", response_model=ConfigResponse)
def get_config(key: str):
    """Get a single configuration value"""
    service = ConfigService()
    value = service.get(key)

    return ConfigResponse(key=key, value=str(value) if value is not None else None)


@router.put("/{key}", response_model=ConfigResponse)
def set_config(key: str, data: ConfigUpdateRequest):
    """Set a configuration value"""
    service = ConfigService()
    config = service.set(key, data.value)

    return ConfigResponse(key=config.key, value=config.value)


@router.delete("/{key}", status_code=204)
def delete_config(key: str):
    """Delete a configuration value"""
    service = ConfigService()

    if not service.exists(key):
        raise HTTPException(status_code=404, detail=f"Configuration key '{key}' not found")

    service.delete(key)
