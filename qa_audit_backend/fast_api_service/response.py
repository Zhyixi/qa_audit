# coding:utf-8
import json

def initResponse():
    responseData = {}
    responseData['responseCode'] = 200
    responseData['responseMessage'] = 'OK'
    return responseData


def parseResponseJson(result):
    responseData= initResponse()
    for result in result.items():
        responseData[result[0]] = result[1]
    return responseData


def setErrorResponse(errorCode, errorMessage):
    responseData = {}
    responseData['responseCode'] = errorCode
    responseData['responseMessage'] = errorMessage
    return responseData

