# Security baseline

2026-12-12

- Anonymous GET /recipes → returns all recipes, including is_public=false ones.
- Anonymous PATCH /recipes/2 → updates the recipe title successfully.
- Anonymous DELETE /recipes/2 → deletes the recipe successfully.
