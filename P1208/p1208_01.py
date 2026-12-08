import sklearn
from sklearn.model_selection import train_test_split
import tensorflow as tf
from tensorflow import keras
import matplotlib.pyplot as plt
import numpy as np
from sklearn.model_selection import cross_validate
from sklearn.linear_model import SGDClassifier

# 1. 데이터 불러오기
(train_data,train_label),(test_data,test_label) = keras.datasets.fashion_mnist.load_data()

# print(len(train_data)) # 60000
# print(len(test_data)) # 10000

# 로지스틱 회귀 - 머신러닝
# 딥러닝 - 사진,음성,영상 비정형화된 데이터 - 데이터 분석하는 용도로 사용
print(train_data.shape) # (60000, 28, 28)
print(test_data.shape) # (10000, 28, 28)

# 이미지 출력
fig,axs = plt.subplots(1,10,figsize=(10,10))
for i in range(10):
    axs[i].imshow(train_data[i],cmap='gray_r')
    axs[i].axis('off')
plt.show()

# 결과값
for i in range(10):
    print(train_label[i],end=' ') # 9 0 0 3 0 2 7 2 5 5 
print()
# print(train_label[i] for i in range(10))
# print(train_label[:10])


# 로지스틱 회귀 - 정규화 작업
# 0-255 색상으로 되어 있음.
# 2. 정규화 작업
train_scaled = train_data / 255


# 3. 2차원형태를 1차원형태로 변경
# (48000, 28, 28) 48000장 , 28픽셀 x 28픽셀 : 2차원형태
# 48000 장 784픽셀 : 1차원형태로 변경
train_scaled = train_scaled.reshape(-1,784)
print('-'*80)
print(train_scaled.shape) # (60000, 784)

# 4. 훈련데이터,테스트데이터 분류
train_scaled,val_scaled,train_label,val_label = train_test_split(train_scaled,train_label,test_size=0.2,random_state=42)


#-----------------------------------------------------------------
# 5. 딥러닝 dense층 구성
# 0-9까지 총 10개
# keras 기본층 : Dense
dense = keras.layers.Dense(10,activation='softmax',input_shape=(784,))

# 6. 모델생성
model = keras.Sequential([dense])
# 0,1,2,3,4......9 -> 원핫인코딩형태로 되어야 함.
# 0000000000,0000000010,0000000100
model.compile(loss='sparse_categorical_crossentropy',metrics=['accuracy'])
print(train_label[:10])

# 7. 모델 훈련
model.fit(train_scaled,train_label,epochs=5)

# 8. 검증
loss,accuracy = model.evaluate(val_scaled,val_label)
print('정확도 : ',accuracy)
print('손실률 : ',loss)