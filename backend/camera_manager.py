class CameraManager:
    def __init__(self):
        from pygrabber.dshow_graph import FilterGraph

        graph = FilterGraph()
        devices = graph.get_input_devices()

        self.map = {}

        for i, name in enumerate(devices):
            n = name.lower()

            if "hd user facing" in n:
                self.map["laptop"] = i
            elif "iriun" in n:
                self.map["iriun"] = i

    def get(self, name):
        return self.map.get(name, -1)