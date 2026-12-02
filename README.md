# CSC4770-IaaS
Class project for CSC4770

Make sure to download jinja2, uvicorn, and fastapi.

How to run:

py -m venv venv

venv\Scripts\activate

pip install -r requirements.txt

python -m pytest -q

python main.py

*had tests added but we can get rid of those if we want

#Error codes and U:
These are some common error codes that you might encounter on the frontend when testing with the frontend (look it up if its not here I only listed the ones I thought we'd encounter):
- 200 -: VM info retrieved successfully
- 202 -: VM creation or termination accepted
- 400 -: Invalid VM template selected
- 404 -: Requested VM does not exist
- 409 -: Duplicate VM name or insufficient host capacity
- 422 -: Invalid VM name or malformed JSON request
- 500 -: Python exception, config problem, or hypervisor failure
- 501 -: VM creation functionality has not been implemented
