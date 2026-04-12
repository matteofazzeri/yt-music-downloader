from pprint import pprint
import musicbrainzngs
from webscraping import *

def Discography(music_video_title):
    musicbrainzngs.set_useragent("linkthatartist", 1)
    
    result = musicbrainzngs.search_artists(artist=music_video_title)
    for artist in result['artist-list']:
        print(u"{id}: {name}".format(id=artist['id'], name=artist["name"]))
        if artist["name"] in music_video_title:
            artist_id = artist['id']
            break

    # result = musicbrainzngs.get_artist_by_id(artist_id)

    limit = 10
    offset = 0

    rgs = musicbrainzngs.browse_release_groups(artist=artist_id, release_type=["album"], limit=limit, offset=offset)["release-group-list"]
    
    albums = dict()

    for rg in rgs:
        print("Getting release_id for", rg["title"], "album...")

        if rg.get("primary-type") != "Album":
            print(f"Error: Primary Type is not Album")
            continue
        
        try: 
            rg_data = musicbrainzngs.get_release_group_by_id(rg["id"], includes=["releases"])

            releases = rg_data["release-group"].get("release-list", [])

            if not releases:
                continue

            release_id = releases[0]["id"]

            rs = musicbrainzngs.get_release_by_id(id=release_id, includes=["recordings"])

            songs = []

            for medium in rs["release"].get("medium-list", []):
                for track in medium.get("track-list", []):
                    s = dict(id = track["id"],
                             number = track["position"],
                             title = track["recording"]["title"],
                             recording_id = track["recording"]["id"],
                             )
                    songs.append(s)

            albums[rg["title"]] = songs
            
        except Exception as e:
            print(f"Error with {rg['title']}: {e}")


    pprint(albums)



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
