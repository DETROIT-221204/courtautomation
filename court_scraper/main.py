# from flask import Flask, render_template, request, redirect, url_for
# import sqlite3
# import requests
# from bs4 import BeautifulSoup
# app=Flask(__name__)
#
# @app.route('/',methods=['GET', 'POST'])
# def home():
#     return render_template('index.html')
#
# if __name__ == "__main__":
#     app.run(debug=True)
import os, time, sqlite3, requests
from datetime import datetime
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from bs4 import BeautifulSoup
