from django.shortcuts import render

def sleep_data(request):
    return render (request,'sleep_data.html')

def feeding_data(request):
    return render (request,'feeding_data.html')
