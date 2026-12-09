import urllib.error
import urllib.request

urls = [
    "https://www.noaa.gov/jetstream/atmosphere/why-is-the-sky-blue",
    "https://science.nasa.gov/earth/earth-atmosphere/why-is-the-sky-blue/",
    "https://www.nasa.gov/universe/what-is-relativity/",
    "https://www.gps.gov/",
    "https://www.nasa.gov/technology/gps/",
    "https://my.clevelandclinic.org/health/symptoms/16293-yawning",
    "https://www.healthline.com/health/why-do-we-yawn",
    "https://www.immunology.org/public-information",
    "https://www.nature.com/scitable/topicpage/immunology/",
    "https://education.nationalgeographic.org/resource/evolution/",
    "https://en.wikipedia.org/wiki/Evolution",
    "https://www.learningscientists.org/blog/2016/8/25-1",
    "https://www.learningscientists.org/spacing",
    "https://www.apa.org/science/about/psa/2016/06/spacing",
    "https://www.oxfordlearning.com/what-is-spaced-repetition/",
    "https://developer.mozilla.org/en-US/docs/Learn_web_development/Howto/Web_mechanics/How_does_the_Internet_work",
    "https://en.wikipedia.org/wiki/Spacing_effect",
    "https://en.wikipedia.org/wiki/Rayleigh_scattering",
    "https://en.wikipedia.org/wiki/Theory_of_relativity",
]

for url in urls:
    req = urllib.request.Request(url, headers={"User-Agent": "ShuaXue/1.0 (local educational app)"})
    try:
        with urllib.request.urlopen(req, timeout=15) as response:
            print(response.status, url)
    except urllib.error.HTTPError as exc:
        print(exc.code, url)
    except Exception as exc:
        print(type(exc).__name__, url)
