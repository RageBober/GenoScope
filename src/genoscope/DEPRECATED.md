# DEPRECATED - GenOScope Legacy Code

This directory contains the legacy GenOScope codebase that has been superseded by the new BioForge architecture in `src/bioforge/`.

## Status: ARCHIVED (Not in use)

The new BioForge architecture provides:
- FastAPI 2.0 with async SQLAlchemy (vs Flask/Celery)
- ARQ for background tasks (vs Celery)
- Modern async patterns throughout
- Cleaner separation of concerns

## Potentially Useful Modules for Future Migration

If you need to reference old implementations:

1. **ML Models** (`ml/pathogenicity_model.py`) - Pathogenicity prediction model
2. **Structural Variants** (`analysis/structural_variants.py`) - SV detection
3. **Clinical Reports** (`reports/clinical_report.py`) - PDF report generation
4. **Billing Integration** (`billing/stripe_integration.py`) - Stripe billing

## Migration Status

| Old Module | New Location | Status |
|------------|--------------|--------|
| genoscope/api | bioforge/api | ✅ Migrated |
| genoscope/pipeline | bioforge/pipeline + bioforge/workers | ✅ Migrated |
| genoscope/integrations | bioforge/integrations | ✅ Migrated |
| genoscope/core | bioforge/core + bioforge/config | ✅ Migrated |
| genoscope/ml | bioforge/ml | 🔄 Pending |
| genoscope/reports | bioforge/reports | 🔄 Pending |
| genoscope/analysis | bioforge/analysis | 🔄 Pending |

## Cleanup Plan

Once all useful code is migrated to the new architecture, this directory should be removed:

```bash
rm -rf src/genoscope
```

Last updated: 2025-01-XX
