from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response

class PaginacionEstandar(PageNumberPagination):
    page_query_param = 'pagina'
    page_size_query_param = 'limite'
    page_size = 10
    max_page_size = 50

    def get_paginated_response(self, data):
        return Response({
            'total': self.page.paginator.count,
            'filas': data
        })