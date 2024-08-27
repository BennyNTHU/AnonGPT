# Use the official continuumio/miniconda3 image as a base
FROM continuumio/miniconda3

# Set the working directory in the container
WORKDIR /app

# Copy the environment.yml file into the container
COPY environment.yml .

# Create the environment:
RUN conda env create -f environment.yml

# Make sure the environment is activated:
SHELL ["conda", "activate", "openai"]

# Copy the current directory contents into the container at /app
COPY . /app

