********************************************************************************
Installation
********************************************************************************

Stable
======

Stable releases are available on PyPI and can be installed with pip.

.. code-block:: bash

    pip install compas_tna


Latest
======

Use the locked development environment to install the COMPAS 3 candidate
on Python 3.12–3.14.

.. code-block:: bash

    git clone https://github.com/blockresearchgroup/compas_tna.git
    cd compas_tna
    uv sync --locked


Development
===========

The locked environment includes the test and build tools.
Install the ``dev`` extra for the documentation tools.

.. code-block:: bash

    uv run --no-sync pytest tests
    uv sync --locked --extra dev
