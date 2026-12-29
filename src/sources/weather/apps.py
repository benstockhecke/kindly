from ..modules import SourceModule


class WeatherSourceConfig(SourceModule):
    name = "sources.weather"
    label = "sources_weather"
    verbose_name = "Wetter"
    default = True
    adapter_class = "adapter.WeatherAdapter"
