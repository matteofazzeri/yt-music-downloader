import pytube #to download yt video

from artist import ArtistDisco, getArtistName

def main():
    url = "https://www.youtube.com/watch?v=xFYQQPAOz7Y"
    txt = getArtistName(url=url)

    print(txt)

    ArtistDisco(txt)


main()


# test URL : https://www.youtube.com/watch?v=xFYQQPAOz7Y - Eminem - Lose Yourself