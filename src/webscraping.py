from selenium import webdriver
from selenium.webdriver.edge.service import Service
from selenium.webdriver.edge.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

edge_driver_path = r"D:\Projects\Gitea\LinkThatArtist\driver\msedgedriver.exe"
service = Service(executable_path=edge_driver_path)
edge_options = Options()
edge_options.add_argument("--headless")
edge_options.add_argument("--disable-gpu") 
edge_options.add_argument("--window-size=1920,1080")  

driver = webdriver.Edge(service=service, options=edge_options)