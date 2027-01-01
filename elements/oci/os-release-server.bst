# Base server os-release (see include/os-release-server.yml); the nvidia
# variant shadows these files with its own repo names.
kind: manual

(@):
  - include/os-release-server.yml

variables:
  os-release-repo: harpy-server
