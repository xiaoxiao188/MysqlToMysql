import argparse
from configparser import ConfigParser
import os

import pymysql

if __name__ == '__main__':
    conn = pymysql.connect(host='localhost',port=3306,user='root',passwd='123456',db='demo')
    cursor = conn.cursor()
    cursor.execute("show create table demo.ceshi")
    res = cursor.fetchone()
    print(res[1])

    # s = 0
    # if s:
    #     print("111")
