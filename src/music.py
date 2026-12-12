import os
import yt_dlp
from pprint import pprint
import musicbrainzngs
from webscraping import *
from ytmusicapi import YTMusic
from pytube import YouTube
from stringEdit import *
from concurrent.futures import ThreadPoolExecutor

ytmusic = YTMusic()

MIN_DURATION = 60000
SKIP_KEYWORDS = {"interlude", "skit", "intro", "outro", "remix", "album", "remastered"}

def Discography(music_video_title):
    musicbrainzngs.set_useragent("linkthatartist", 1)
    
    result = musicbrainzngs.search_artists(artist=music_video_title)
    for artist in result['artist-list']:
        print(u"{id}: {name}".format(id=artist['id'], name=artist["name"]))
        if artist["name"] in music_video_title:
            artist_name = artist['name']
            artist_id = artist['id']
            break

    # result = musicbrainzngs.get_artist_by_id(artist_id)

    limit = 1
    offset = 0
    page = 0
    rgs = []
    
    print(f"fetching page {page}..")
    page_rgs = musicbrainzngs.browse_release_groups(artist=artist_id, limit=limit)
    # pprint(page_rgs)
    rgs += page_rgs["release-group-list"]
    
    """ if "release-group-count" in page_rgs:
        count = page_rgs["release-group-count"]
    
    while len(page_rgs["release-group-list"]) >= limit:
        offset += limit
        page += 1
        print(f"fetching page {page}..")
        page_rgs = musicbrainzngs.browse_release_groups(artist=artist_id, limit=limit, offset=offset)
        # pprint(page_rgs)
        rgs += page_rgs["release-group-list"] """
    
    albums = []
    album = {}

    for rg in rgs:
        # print("Getting release_id for", rg["title"], "album...")

        primary = rg.get("primary-type")
        secondary = rg.get("secondary-type-list", [])

        if primary != "Album" or secondary:
            # print(f"Skipping {rg['title']} ({primary}, {secondary})")
            continue
        
        try: 
            rg_data = musicbrainzngs.get_release_group_by_id(rg["id"], includes=["releases"])

            releases = rg_data["release-group"].get("release-list", [])

            if not releases:
                continue

            release_id = releases[0]["id"]

            rs = musicbrainzngs.get_release_by_id(id=release_id, includes=["recordings"])
            
            print(f"fetching {rg["title"]}'s songs..")

            songs = []

            for medium in rs["release"].get("medium-list", []):
                for track in medium.get("track-list", []):
                    title = track["recording"]["title"].lower()
                    length = track.get("length") or track["recording"].get("length")

                    if not length:
                        continue

                    if int(length) < MIN_DURATION:
                        continue

                    if any(k in title for k in SKIP_KEYWORDS):
                        continue
                    
                    songs.append({
                        "id": track["id"],
                        "number": track["position"],
                        "title": track["recording"]["title"],
                        "recording_id": track["recording"]["id"],
                        "length": int(length)
                    })

            album[rg["title"]] = songs
            albums.append(album)
            
        except Exception as e:
            print(f"Error with {rg['title']}: {e}")


    # pprint(albums)
        
    print(f"Number of album {len(albums)}")
    
    return albums, artist_name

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

def is_match(result, track):
    title = normalize(result.get("title", ""))
    
    track_n = normalize(track)
    
    return track_n in title and not any(k in title for k in SKIP_KEYWORDS)

def search_song(artist, track):
    results = ytmusic.search(f"{artist} {track}")
    # pprint(results)
    for r in results:
        if is_match(r, track):
            print(f"YT link with title {r.get("title", "")} has been found")
            return r["videoId"]
    
    return None

def get_url(video_id):
    return f"https://www.youtube.com/watch?v={video_id}"


""" def download_audio(url):
    yt = YouTube(url)
    print(f"Title: {yt.title}")
    stream = yt.streams.filter(only_audio=True).first()
    stream.download("/tmp") """
    
def download_audio(url, artist, album, track):
    if not already_downloaded(f"downloads/{safe_filename(artist)}/{safe_filename(album)}/{safe_filename(track)}"):
        ydl_opts = {
            "format": "bestaudio/best",
            "outtmpl": f"downloads/{safe_filename(artist)}/{safe_filename(album)}/{safe_filename(track)}.%(ext)s",
            "quiet": True,
            "postprocessors": [{
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "192",
            }],
        }

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])

def safe_download(args):
    url, artist, album, track = args
    
    for i in range(3):
        try:
            download_audio(url, artist, album, track)
            return
        except Exception:
            if i == 2:
                print(f"Failed permanently: {track} : {url}")

def download_many(songs):
    with ThreadPoolExecutor(max_workers=5) as executor:
        executor.map(safe_download, songs)

def already_downloaded(path):
    return os.path.exists(path + ".mp3")