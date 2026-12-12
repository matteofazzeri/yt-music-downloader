import pytube #to download yt video

from music import *

def main():
    url = "https://www.youtube.com/watch?v=xFYQQPAOz7Y"
    
    name = getArtistName(url=url)
    albums, artist = Discography(name)
    songs = []
    
    for album in albums:
        for title in album:
            print(f"{title}: ")
            for song in album[title]:
                # print(f"{song['number']}. {song['title']}")
                
                video_id = search_song(artist=artist, track=song['title'])
                video_url = get_url(video_id=video_id)
        
                if video_url:                    
                    # print(f"{video_url} - {artist} - {title} - {song['title']} ")
                    
                    songs.append((video_url, artist, title, song['title']))

    download_many(songs)

    
    
    
    
main()


# test URL : https://www.youtube.com/watch?v=xFYQQPAOz7Y - Eminem - Lose Yourself