# Makefile for image_healer C backend
CC      = gcc
CFLAGS  = -std=c99 -Wall -O2
LIBS    = -lm
SRC_DIR = src
SRCS    = $(SRC_DIR)/image_healer.c $(SRC_DIR)/analysis.c $(SRC_DIR)/logic.c $(SRC_DIR)/spectral.c
OUT     = $(SRC_DIR)/image_healer

all:
	$(CC) $(CFLAGS) $(SRCS) -o $(OUT) $(LIBS)
	@echo "Compiled → $(OUT)"

clean:
	rm -f $(OUT)
