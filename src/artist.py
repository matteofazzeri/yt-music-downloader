from pprint import pprint
import musicbrainzngs
from webscraping import *


def ArtistDisco(music_video_title):
    musicbrainzngs.set_useragent("linkthatartist", 1)
    
    result = musicbrainzngs.search_artists(artist=music_video_title)
    for artist in result['artist-list']:
        print(u"{id}: {name}".format(id=artist['id'], name=artist["name"]))
        if artist["name"] in music_video_title:
            artist_id = artist['id']
            break

    result = musicbrainzngs.get_artist_by_id(artist_id)

    pprint(result)



def getArtistName(url):
    title_text = None  # Initialize outside try block
    try:
        driver.get(url)

        wait = WebDriverWait(driver, 10)
        title_element = wait.until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "h1.ytd-watch-metadata yt-formatted-string"))
        )
        title_text = title_element.text     

    except Exception as e:
        print(f"Error: {e}")
    finally:
        driver.close()  # Or .quit()
    
    return title_text  # Now it exists even if exception occurred (will return None)
