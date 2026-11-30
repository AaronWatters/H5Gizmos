
import traceback

from . import gizmo_server
from H5Gizmos import new_identifier
import numpy as np

STDInterface = gizmo_server.STDInterface

class RawPostBox:

    """
    A post/get end point which triggers a callback when it receives a POST or GET request.

    Callback signature of form:

        callback(info, request)

    where info is a gizmo_server.RequestUrlInfo object.
    and request is the standard aiohttp.web.Request object.
    """

    def __init__(self, filename, callback, for_gizmo, response_content_type="text/plain", response_text="OK"):
        self.filename = filename
        self.callback = callback
        self.for_gizmo = for_gizmo
        self.for_manager = for_gizmo._manager
        self.response_content_type = response_content_type
        self.response_text = response_text

    def endpoint(self, *path):
        fullpath = [self.filename] + list(path)
        pathstr = "/".join(fullpath)
        gizmo = self.for_gizmo
        mgr = self.for_manager
        return mgr.local_url(for_gizmo=gizmo, method="http", filename=pathstr)

    async def handle_get(self, info, request, interface=STDInterface):
        try:
            await self.process_request(info, request)
        except Exception as e:
            traceback.print_exc()
            status = 501
            msg = ("Error processing request: \n" + str(e))
            response_bytes = msg.encode()
            return interface.respond(body=response_bytes, content_type="text/plain", status=status)
            raise
        response_bytes = self.response_text.encode()
        return interface.respond(body=response_bytes, content_type=self.response_content_type)

    async def handle_post(self, info, request, interface=STDInterface):
        return await self.handle_get(info, request, interface=interface)

    async def process_request(self, info, request):
        self.callback(info, request)

class InterpretedPostBox(RawPostBox):

    """
    A post/get end point which interprets the request and triggers a callback.

    callback signature of form:

        callback(body, query_parameters)

    body is the content of the POST request as bytes, None for a GET request.
    query_parameters is a str->str dictionary of query parameters from the URL.
    """

    def __init__(self, filename, callback, for_gizmo, response_content_type="text/plain", response_text="OK"):
        self.interpreted_callback = callback
        super().__init__(filename, None, for_gizmo, response_content_type, response_text)

    async def process_request(self, info, request):
        body = None
        if request.method == "POST":
            body = await request.content.read()
        query_parameters = dict(request.query)
        self.interpreted_callback(body, query_parameters)

def prepare_array(body, query_parameters):
    """
    Prepare an array buffer from the request body and query parameters.

    Require parameters like:
        {'shape': '3,4', 'dtype': 'float32'}

    The body should contain the raw bytes of the array data matching 
    the specified shape and dtype.

    Return the numpy array constructed from the body, shape, and dtype.
    """
    shape_str = query_parameters.get('shape')
    dtype = query_parameters.get('dtype')
    if shape_str is None or dtype is None:
        raise ValueError("Missing required query parameters 'shape' or 'dtype'.")
    shape = tuple(map(int, shape_str.split(',')))
    return np.frombuffer(body, dtype=dtype).reshape(shape)

class ArrayPostBox(InterpretedPostBox):

    """
    A post/get end point which interprets the request and prepares an array buffer.

    callback signature of form:

        callback(array, query_parameters)

    array is the numpy array constructed from the POST body and query parameters.
    query_parameters is a str->str dictionary of query parameters from the URL.
    """
    def __init__(self, filename, callback, for_gizmo, response_content_type="text/plain", response_text="OK"):
        self.array_callback = callback
        super().__init__(filename, self.dispatch_array, for_gizmo, response_content_type, response_text)

    def dispatch_array(self, body, query_parameters):
        array = prepare_array(body, query_parameters)
        self.array_callback(array, query_parameters)

'''not ready for publication
class MethodPostBox(RawPostBox):

    """
    A post end point which triggers a method chain when it receives a POST request.
    """

    def __init__(self, filename, target, for_gizmo, response_content_type="text/plain", response_text="OK"):
        self.target = target
        super().__init__(filename, self.dispatch_method, for_gizmo, response_content_type, response_text)

    def dispatch_method(self, info, request):
        target = self.target
        apath = info.additional_path
        if len(apath) < 1:
            if callable(target):
                return target(info, request)
        for name in target:
            target = getattr(target, name)
        return target(info, request)'''