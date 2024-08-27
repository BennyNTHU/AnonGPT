# Use the official continuumio/miniconda3 image as a base
FROM continuumio/miniconda3

# Set the working directory in the container
WORKDIR /app

# Copy the environment.yml file into the container
COPY environment.yml .

# Create the environment:
RUN conda env create -f environment.yml

# Make sure the environment is activated:
SHELL ["conda", "run", "-n", "base", "/bin/bash", "-c"]

# Install additional dependencies if needed
# RUN conda install -n your_env_name <package_name> 

# Copy the current directory contents into the container at /app
COPY . /app

# Command to activate the environment and run the application
CMD ["conda", "run", "--no-capture-output", "-n", "base", "python", "main.py"]
