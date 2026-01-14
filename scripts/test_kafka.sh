docker exec -it kafka kafka-topics.sh --create --topic test-topic --bootstrap-server localhost:9092

# docker exec -it kafka kafka-console-producer.sh --topic test-topic --bootstrap-server localhost:9092
# docker exec -it kafka kafka-console-consumer.sh --topic test-topic --from-beginning --bootstrap-server localhost:9092