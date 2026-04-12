import pytube #to download yt video

from music import Discography, getArtistName

def main():
    url = "https://www.youtube.com/watch?v=xFYQQPAOz7Y"
    
    name = getArtistName(url=url)

    Discography(name)


main()


# test URL : https://www.youtube.com/watch?v=xFYQQPAOz7Y - Eminem - Lose Yourself
