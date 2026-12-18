Boxes
=====

``abag.boxes`` creates regular boxes from municipality geometries.

.. warning::

   Importing this module reads
   ``ATKIS-BASIS-DLM/DLM_75003_AX_KOMMUNGEBIET.shp`` relative to the
   current working directory and creates the module-level variables
   ``gemeinden`` and ``boxes``. This page is written manually so the
   documentation build does not trigger that file access.

.. py:function:: abag.boxes.make_boxes(area, size=10000)

   Create a GeoDataFrame of regular boxes intersecting the supplied area.

   :param area: GeoDataFrame containing the area to cover.
   :param size: Box side length in the coordinate units of ``area``.
   :return: A GeoDataFrame containing the intersecting boxes.

.. py:data:: abag.boxes.gemeinden

   Municipality geometries loaded from the Shapefile at import time.

.. py:data:: abag.boxes.boxes

   Boxes created from ``gemeinden`` with a side length of 10,000 coordinate
   units at import time.
